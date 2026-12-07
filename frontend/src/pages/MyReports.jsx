import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { PlusCircle, FileText, Radio } from 'lucide-react';
import LiveTrackingMap from '../components/map/LiveTrackingMap';
import ReportCard from '../components/reports/ReportCard';
import Loader from '../components/common/Loader';
import Button from '../components/common/Button';
import { useRescueTracking } from '../hooks/useRescueTracking';
import { reportService } from '../services/reportService';
import { formatRelativeTime, getReportStatus, parseUtcDate } from '../utils/constants';
import { canOpenLiveRescue } from '../utils/rescueProgress';

function ActiveRescueMap({ report }) {
  const { trackingData, loading, error, wsConnected } = useRescueTracking(report.id);
  const lastFix = parseUtcDate(trackingData?.last_location_update);
  const status = getReportStatus(trackingData?.status || report.status);
  const gpsText = trackingData?.location_is_demo ? 'Simulated vehicle position'
    : !lastFix ? 'Waiting for vehicle GPS'
    : Date.now() - lastFix.getTime() < 35000 ? `GPS updated ${formatRelativeTime(lastFix)}`
      : 'Showing the last known vehicle location';

  return (
    <>
      <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '0.75rem', margin: '0.75rem 0' }}>
        <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <span className={`status-pill ${status.badgeClass}`}>{status.label}</span>
          {trackingData?.team_name && <strong>{trackingData.team_name}</strong>}
          {trackingData && <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>{gpsText}</span>}
        </div>
        <Link className="btn btn-secondary" to={`/tracking/${report.id}`}>Open full tracking</Link>
      </div>
      {loading ? <Loader label="Opening rescue map…" /> : error || !trackingData ? (
        <p role="status">{error || 'Live tracking is temporarily unavailable.'}</p>
      ) : (
        <LiveTrackingMap
          animalLat={trackingData.animal_latitude}
          animalLng={trackingData.animal_longitude}
          animalTitle={trackingData.title}
          animalAddress={trackingData.animal_address}
          vehicleLat={trackingData.team_latitude}
          vehicleLng={trackingData.team_longitude}
          vehicleAccuracy={trackingData.team_accuracy}
          isDemo={trackingData.location_is_demo}
          teamName={trackingData.team_name || 'Rescue team'}
          height={360}
        />
      )}
      {trackingData && !wsConnected && <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: '0.5rem' }}>Checking for updates</p>}
    </>
  );
}

const MyReports = () => {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [selectedCaseId, setSelectedCaseId] = useState(null);

  useEffect(() => {
    let cancelled = false;
    let fetching = false;
    const fetchMyReports = async () => {
      if (cancelled || fetching) return;
      fetching = true;
      try {
        const data = await reportService.getReports({ my_reports_only: true });
        if (!cancelled) {
          setReports(data);
          setLoadError('');
        }
      } catch (err) {
        if (!cancelled) setLoadError(err.response?.status === 401
          ? 'Sign in with the account that submitted the case to see its live map.'
          : 'Could not load your cases. Retrying shortly.');
      } finally {
        fetching = false;
        if (!cancelled) setLoading(false);
      }
    };

    void fetchMyReports();
    const checkVisible = () => {
      if (!document.hidden) void fetchMyReports();
    };
    const timer = setInterval(checkVisible, 3000);
    document.addEventListener('visibilitychange', checkVisible);
    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener('visibilitychange', checkVisible);
    };
  }, []);

  const activeRescues = reports
    .filter((report) => canOpenLiveRescue(report.status, report.assigned_team_id))
    .sort((a, b) => (parseUtcDate(b.accepted_at)?.getTime() || 0) - (parseUtcDate(a.accepted_at)?.getTime() || 0));
  const activeRescue = activeRescues.find((report) => report.id === selectedCaseId) || activeRescues[0];

  return (
    <div className="page-container">
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '2rem' }}>
        <div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <FileText color="var(--primary)" />
            My Submitted Cases
          </h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Follow the rescue team here when a case is accepted.
          </p>
        </div>

        <Link to="/report">
          <Button variant="primary" icon={PlusCircle}>
            Report New Case
          </Button>
        </Link>
      </div>

      {activeRescue && (
        <section className="card" aria-labelledby="active-rescue-heading" style={{ marginBottom: '1.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
            <h2 id="active-rescue-heading" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '1.1rem' }}>
              <Radio size={18} color="var(--primary)" />
              Live Rescue Tracking
            </h2>
            {activeRescues.length > 1 ? (
              <select aria-label="Rescue case to track" value={activeRescue.id} onChange={(event) => setSelectedCaseId(Number(event.target.value))}>
                {activeRescues.map((report) => <option key={report.id} value={report.id}>#{report.id} {report.title}</option>)}
              </select>
            ) : (
              <span>#{activeRescue.id} {activeRescue.title}</span>
            )}
          </div>
          <ActiveRescueMap key={activeRescue.id} report={activeRescue} />
        </section>
      )}

      {loading ? (
        <Loader label="Fetching your cases..." />
      ) : loadError && reports.length === 0 ? (
        <div className="card" role="status">{loadError}</div>
      ) : reports.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: '4rem 2rem' }}>
          <FileText size={48} color="var(--text-muted)" style={{ marginBottom: '1rem' }} />
          <h3 style={{ fontSize: '1.2rem', fontWeight: 700, marginBottom: '0.5rem' }}>No Reports Submitted Yet</h3>
          <p style={{ color: 'var(--text-muted)', marginBottom: '1.5rem', maxWidth: 420, margin: '0 auto 1.5rem' }}>
            You haven't reported any animal incidents yet. Whenever you spot an animal in distress, file an alert to summon help.
          </p>
          <Link to="/report">
            <Button variant="primary" icon={PlusCircle}>
              Submit Incident Report
            </Button>
          </Link>
        </div>
      ) : (
        <div className="grid-3">
          {reports.map((report) => (
            <ReportCard key={report.id} report={report} />
          ))}
        </div>
      )}
    </div>
  );
};

export default MyReports;
