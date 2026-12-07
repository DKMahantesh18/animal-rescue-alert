import React, { useState, useEffect } from 'react';
import { useParams, Link, useNavigate, useSearchParams } from 'react-router-dom';
import { MapPin, Calendar, User, Phone, Shield, ArrowLeft, CheckCircle2, Navigation, Clock, Radio, AlertTriangle } from 'lucide-react';
import ReportStatus from '../components/reports/ReportStatus';
import RescueTimeline from '../components/reports/RescueTimeline';
import RescueMap from '../components/map/RescueMap';
import LiveTrackingMap from '../components/map/LiveTrackingMap';
import Loader from '../components/common/Loader';
import Button from '../components/common/Button';
import { reportService } from '../services/reportService';
import { rescueService } from '../services/rescueService';
import { trackingSocketUrl } from '../services/api';
import { useRescueGps } from '../context/RescueGpsContext';
import { useAuth } from '../context/AuthContext';
import { REPORT_STATUSES, calculateDistanceKm, parseUtcDate } from '../utils/constants';
import RescueTracking from './RescueTracking';

const COMPLETED_STATUSES = ['rescued', 'animal_rescued', 'completed', 'closed'];

const ReportDetails = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { isRescueTeam, user, loading: authLoading } = useAuth();
  const { missions, start, stop } = useRescueGps();

  const [report, setReport] = useState(null);
  const showTracking = !authLoading && !isRescueTeam && report && user?.id === report.reporter_id
    && String(report.id) === id && report.assigned_team_id != null && searchParams.get('details') !== '1';
  const [nearbyTeams, setNearbyTeams] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [selectedStatus, setSelectedStatus] = useState('');
  const [updating, setUpdating] = useState(false);
  const [updateMsg, setUpdateMsg] = useState('');
  const [userCoords, setUserCoords] = useState(null);
  const gpsTelemetry = missions[id];
  const gpsTrackingActive = gpsTelemetry?.active;
  const gpsError = gpsTelemetry?.error;
  const reportGpsTime = parseUtcDate(report?.last_location_update);
  const localFixIsLatest = gpsTelemetry?.updatedAt && (!reportGpsTime || gpsTelemetry.updatedAt >= reportGpsTime);
  const stopLiveGps = () => stop(id);
  const startLiveGps = () => start(id);

  useEffect(() => {
    if (report && String(report.id) === id && gpsTrackingActive &&
        (!report.assigned_team_id || COMPLETED_STATUSES.includes((report.status || '').toLowerCase().trim()))) {
      stop(id);
    }
  }, [report, id, gpsTrackingActive, stop]);

  useEffect(() => {
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => setUserCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
        () => {},
        { timeout: 8000 }
      );
    }
  }, []);

  const getDirectionsUrl = () => {
    if (!report || report.latitude == null || report.longitude == null) return '#';
    const dest = `${report.latitude},${report.longitude}`;
    if (userCoords && userCoords.lat != null && userCoords.lng != null) {
      return `https://www.google.com/maps/dir/?api=1&origin=${userCoords.lat},${userCoords.lng}&destination=${dest}&travelmode=driving`;
    }
    return `https://www.google.com/maps/dir/?api=1&destination=${dest}&travelmode=driving`;
  };

  useEffect(() => {
    if (showTracking) return;
    let isUnmounted = false;
    let reconnectTimer = null;
    let pingTimer = null;
    let ws = null;

    const fetchReport = async (isBackground = false) => {
      try {
        const data = await reportService.getReportById(id);
        if (isUnmounted) return;

        setReport((prev) => {
          if (!prev || prev.id !== data.id || prev.assigned_team_id !== data.assigned_team_id) return data;
          if (prev.last_location_update) {
            const prevTime = parseUtcDate(prev.last_location_update)?.getTime();
            const dataTime = parseUtcDate(data.last_location_update)?.getTime();
            if (prevTime && (!dataTime || dataTime < prevTime)) {
              return {
                ...data,
                team_latitude: prev.team_latitude,
                team_longitude: prev.team_longitude,
                team_accuracy: prev.team_accuracy,
                location_is_demo: prev.location_is_demo,
                last_location_update: prev.last_location_update
              };
            }
          }
          return data;
        });

        if (!isBackground) {
          setSelectedStatus(data.status);

          if (!data.assigned_team_id) {
            const nearby = await reportService.getNearbyTeams(id).catch(() => []);
            if (!isUnmounted) setNearbyTeams(nearby);
          }
        }
      } catch (err) {
        if (!isBackground && !isUnmounted) {
          setError('Report not found or server error.');
        }
      } finally {
        if (!isBackground && !isUnmounted) {
          setLoading(false);
        }
      }
    };

    const connectWs = () => {
      if (isUnmounted) return;
      try {
        ws = new WebSocket(trackingSocketUrl('/ws/rescues/' + id));

        ws.onopen = () => {
          fetchReport(true);
          if (pingTimer) clearInterval(pingTimer);
          pingTimer = setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) ws.send('ping');
          }, 20000);
        };

        ws.onmessage = (event) => {
          if (event.data === 'pong') return;
          try {
            const msg = JSON.parse(event.data);
            if (msg.report_id && String(msg.report_id) !== String(id)) return;
            if (msg.type === 'location_update') {
              setReport((prev) => {
                if (!prev) return prev;
                if (msg.timestamp && prev.last_location_update) {
                  const msgTime = parseUtcDate(msg.timestamp)?.getTime();
                  const prevTime = parseUtcDate(prev.last_location_update)?.getTime();
                  if (!isNaN(msgTime) && !isNaN(prevTime) && msgTime < prevTime) return prev;
                }
                return {
                  ...prev,
                  assigned_team_id: msg.rescue_team_id || prev.assigned_team_id,
                  team_latitude: msg.latitude ?? prev.team_latitude,
                  team_longitude: msg.longitude ?? prev.team_longitude,
                  team_accuracy: msg.accuracy ?? prev.team_accuracy,
                  location_is_demo: msg.is_demo ?? prev.location_is_demo,
                  last_location_update: msg.timestamp || prev.last_location_update,
                  status: msg.status || prev.status
                };
              });
            } else if (msg.type === 'status_update') {
              setReport((prev) =>
                prev
                  ? {
                      ...prev,
                      status: msg.status || prev.status,
                      assigned_team_id: msg.rescue_team_id || prev.assigned_team_id
                    }
                  : prev
              );
              setSelectedStatus((curr) => msg.status || curr);
              fetchReport(true);
            }
          } catch (e) {
            console.error('Error processing ReportDetails WS message:', e);
          }
        };

        ws.onclose = () => {
          if (pingTimer) clearInterval(pingTimer);
          if (!isUnmounted) reconnectTimer = setTimeout(connectWs, 3000);
        };

        ws.onerror = () => ws.close();
      } catch (e) {
        console.error('Failed to connect ReportDetails WebSocket:', e);
      }
    };

    fetchReport(false);
    connectWs();
    const pollInterval = setInterval(() => fetchReport(true), 5000);

    return () => {
      isUnmounted = true;
      clearInterval(pollInterval);
      if (pingTimer) clearInterval(pingTimer);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, [id, isRescueTeam, showTracking]);

  const handleStatusUpdate = async (e) => {
    e.preventDefault();
    setUpdating(true);
    setUpdateMsg('');

    try {
      const updated = await reportService.updateReportStatus(id, {
        status: selectedStatus
      });
      setReport(updated);
      const normStatus = (updated.status || selectedStatus || '').toLowerCase().trim();
      if (COMPLETED_STATUSES.includes(normStatus)) {
        stopLiveGps();
        setUpdateMsg('Status updated & live GPS tracking stopped.');
      } else if (
        updated.assigned_team_id &&
        ['on_the_way', 'ontheway', 'en_route', 'enroute', 'arrived', 'rescue_in_progress', 'in_progress'].includes(normStatus)
      ) {
        if (!gpsTrackingActive) {
          startLiveGps();
        }
        setUpdateMsg('Status updated. The map will update when a GPS fix is shared.');
      } else {
        setUpdateMsg('Status updated successfully! Reporter notified.');
      }
    } catch (err) {
      alert('Failed to update report status.');
    } finally {
      setUpdating(false);
    }
  };

  const [accepting, setAccepting] = useState(false);
  const [acceptError, setAcceptError] = useState(null);
  const handleDirectAccept = async () => {
    if (!report.can_accept || String(report.id) !== id || accepting) return;
    setAccepting(true);
    setAcceptError(null);
    setUpdateMsg('');
    try {
      const updated = await rescueService.acceptRequest(id);
      startLiveGps();
      navigate(`/rescue-navigation/${updated.id}`);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setAcceptError({
        reportId: id,
        message: typeof detail === 'string' ? detail : 'Could not accept this rescue request. Try again.'
      });
      if ([403, 409].includes(err.response?.status)) {
        setReport((current) => String(current?.id) === id ? { ...current, can_accept: false } : current);
      }
    } finally {
      setAccepting(false);
    }
  };

  if (showTracking) return <RescueTracking embedded />;
  if (loading) return <Loader label="Fetching report details..." />;
  if (error || !report) {
    return (
      <div className="page-container" style={{ textAlign: 'center', padding: '3rem' }}>
        <h2 style={{ color: 'var(--danger)' }}>{error || 'Report not found'}</h2>
        <Link to="/" style={{ color: 'var(--primary)', marginTop: '1rem', display: 'inline-block' }}>
          ← Return to Home
        </Link>
      </div>
    );
  }

  const formattedDate = (parseUtcDate(report.created_at) || new Date(report.created_at)).toLocaleString();

  return (
    <div className="page-container">
      <Link to="/" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: '1.5rem' }}>
        <ArrowLeft size={18} />
        Back to Listings
      </Link>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 380px', gap: '2rem' }}>
        {/* Main Details Panel */}
        <div>
          <div className="card" style={{ marginBottom: '1.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
              <span className={`role-pill severity-${report.severity}`} style={{ fontSize: '0.8rem', padding: '0.3rem 0.75rem' }}>
                {report.severity.toUpperCase()} PRIORITY
              </span>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                <Calendar size={14} />
                {formattedDate}
              </span>
            </div>

            <h1 style={{ fontSize: '1.75rem', fontWeight: 800, marginBottom: '1rem', color: 'var(--text-main)' }}>
              {report.title}
            </h1>

            {/* Timeline Progress */}
            <ReportStatus currentStatus={report.status} />

            {/* Live Delivery-Style Tracking Link */}
            <div style={{ marginTop: '1rem', padding: '1rem', background: '#f0f9ff', borderRadius: 'var(--radius-sm)', border: '1px solid #bae6fd', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
              <div>
                <div style={{ fontWeight: 700, color: '#0369a1', fontSize: '0.95rem' }}>
                  📡 Live Delivery-Style Rescue Tracking
                </div>
                <div style={{ fontSize: '0.8rem', color: '#0c4a6e', marginTop: '0.15rem' }}>
                  {report.assigned_team_id
                    ? 'Rescue unit is assigned. View live GPS vehicle coordinates, distance, and ETA.'
                    : 'Searching for rescue team… This page updates automatically after assignment.'}
                </div>
              </div>

              <Link to={isRescueTeam && report.assigned_team?.leader_id === user?.id
                ? `/rescue-navigation/${report.id}` : `/tracking/${report.id}`}
                className="btn btn-primary" style={{ padding: '0.45rem 1rem', fontSize: '0.85rem' }}>
                Open Live Tracking Map →
              </Link>
            </div>

            <div style={{ borderTop: '1px solid var(--border)', paddingTop: '1.25rem', marginTop: '1rem' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.5rem' }}>Incident Narrative</h3>
              <p style={{ color: 'var(--text-main)', lineHeight: 1.6, whiteSpace: 'pre-line' }}>
                {report.description}
              </p>
            </div>
          </div>

          {/* Photo Evidence Card */}
          {report.photo_url && (
            <div className="card" style={{ marginBottom: '1.5rem' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.75rem' }}>Photo Evidence</h3>
              <div style={{ borderRadius: 'var(--radius-md)', overflow: 'hidden', maxHeight: 400, backgroundColor: '#0f172a', textAlign: 'center' }}>
                <img src={report.photo_url} alt={report.title} style={{ maxWidth: '100%', maxHeight: 400, objectFit: 'contain' }} />
              </div>
            </div>
          )}

          {/* Rescue Status Lifecycle Timeline Card */}
          <div className="card" style={{ marginBottom: '1.5rem' }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Clock color="var(--primary)" />
              Rescue Operation Timeline
            </h3>
            <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
              Continuous chronological tracking of verified dispatch milestones and team response actions.
            </p>
            <RescueTimeline key={`${report.id}-${report.status}`} reportId={report.id} />
          </div>

          {/* Incident Location Map */}
          <div className="card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <MapPin color="var(--primary)" />
                Incident Coordinates
              </h3>
              {report.latitude != null && report.longitude != null && (
                <a
                  href={getDirectionsUrl()}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary"
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.35rem',
                    fontSize: '0.8rem',
                    fontWeight: 700,
                    padding: '0.35rem 0.75rem',
                    color: '#1d4ed8',
                    background: '#eff6ff',
                    border: '1px solid #bfdbfe',
                    borderRadius: 'var(--radius-sm)',
                    textDecoration: 'none'
                  }}
                  title="Open Google Maps driving directions"
                >
                  <Navigation size={13} />
                  <span>Get Directions</span>
                </a>
              )}
            </div>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
              {report.address || `Latitude: ${report.latitude.toFixed(5)}, Longitude: ${report.longitude.toFixed(5)}`}
            </p>
            {report.assigned_team_id ? (
              <LiveTrackingMap
                animalLat={report.latitude}
                animalLng={report.longitude}
                animalTitle={report.title}
                animalAddress={report.address}
                vehicleLat={(localFixIsLatest ? gpsTelemetry.lat : report.team_latitude) ?? report.assigned_team?.latitude}
                vehicleLng={(localFixIsLatest ? gpsTelemetry.lng : report.team_longitude) ?? report.assigned_team?.longitude}
                vehicleAccuracy={localFixIsLatest ? gpsTelemetry.accuracy : report.team_accuracy}
                isDemo={report.location_is_demo && !localFixIsLatest}
                teamName={report.assigned_team?.name || 'Assigned Rescue Unit'}
                height={340}
              />
            ) : (
              <div style={{ height: 320 }}>
                <RescueMap reports={[report]} center={[report.latitude, report.longitude]} zoom={15} />
              </div>
            )}
          </div>
        </div>

        {/* Sidebar Controls & Meta */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {/* Rescue Team Operations Control Panel */}
          {isRescueTeam && (
            <div className="card" style={{ borderTop: '4px solid var(--primary)' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <Shield color="var(--primary)" />
                Rescue Dispatch Control
              </h3>

              {updateMsg && (
                <div style={{ padding: '0.65rem', background: 'var(--success-light)', color: 'var(--success)', borderRadius: 'var(--radius-sm)', fontSize: '0.825rem', marginBottom: '1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                  <CheckCircle2 size={16} />
                  <span>{updateMsg}</span>
                </div>
              )}

              {acceptError?.reportId === id && (
                <p role="alert" style={{ color: 'var(--danger)', fontSize: '0.825rem', marginBottom: '0.75rem' }}>
                  {acceptError.message}
                </p>
              )}

              {String(report.id) === id && !report.assigned_team_id && ['pending', 'pending_dispatch'].includes(report.status) && (
                <div style={{ marginBottom: '1.25rem', paddingBottom: '1.25rem', borderBottom: '1px solid var(--border)' }}>
                  <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
                    {report.can_accept
                      ? 'Your unit can accept this request.'
                      : 'An active unit with a registered base within the dispatch radius can accept this request.'}
                  </p>
                  {report.can_accept && (
                    <Button
                      variant="danger"
                      loading={accepting}
                      disabled={accepting}
                      onClick={handleDirectAccept}
                      style={{ width: '100%', padding: '0.65rem' }}
                    >
                      🚨 ACCEPT RESCUE REQUEST
                    </Button>
                  )}
                </div>
              )}

              {report.assigned_team_id && (user?.role === 'admin' || report.assigned_team?.leader_id === user?.id) && (
                <form onSubmit={handleStatusUpdate}>
                  <div className="form-group">
                    <label className="form-label">Workflow Status</label>
                    <select className="form-select" value={selectedStatus} onChange={(e) => setSelectedStatus(e.target.value)}>
                      {REPORT_STATUSES.map(s => (
                        <option key={s.value} value={s.value}>{s.label}</option>
                      ))}
                    </select>
                  </div>

                  <Button type="submit" variant="primary" loading={updating} style={{ width: '100%' }}>
                    Update Operations
                  </Button>
                </form>
              )}

              {report.assigned_team_id && !COMPLETED_STATUSES.includes((report.status || '').toLowerCase().trim()) && (
                <div style={{ marginTop: '1rem', paddingTop: '1rem', borderTop: '1px solid var(--border)' }}>
                  {gpsTrackingActive ? (
                    <button
                      type="button"
                      onClick={stopLiveGps}
                      className="btn btn-danger"
                      style={{ width: '100%', fontSize: '0.85rem', fontWeight: 700 }}
                    >
                      ⏹️ Stop Live GPS Broadcast
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={startLiveGps}
                      className="btn btn-success"
                      style={{ width: '100%', fontSize: '0.85rem', fontWeight: 700, background: '#059669', color: 'white' }}
                    >
                      <Radio size={15} />
                      <span>📡 Start Live GPS Broadcast</span>
                    </button>
                  )}

                  {gpsTrackingActive && gpsTelemetry?.lat != null && gpsTelemetry?.lng != null && (
                    <div style={{ marginTop: '0.6rem', padding: '0.55rem 0.75rem', background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem', color: '#047857', fontWeight: 600 }}>
                      🛰️ Live Vehicle: {gpsTelemetry.lat.toFixed(5)}, {gpsTelemetry.lng.toFixed(5)}
                      {gpsTelemetry.accuracy != null ? ` (±${gpsTelemetry.accuracy}m)` : ''}
                    </div>
                  )}

                  {gpsTrackingActive && !gpsTelemetry?.updatedAt && !gpsError && <p role="status">Waiting for the first GPS fix.</p>}
                  {gpsError && (
                    <div style={{ marginTop: '0.6rem', padding: '0.55rem 0.75rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem', color: '#b91c1c', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <AlertTriangle size={14} />
                      <span>{gpsError}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Recommended Nearby Units Card */}
          {nearbyTeams.length > 0 && !report.assigned_team_id && (
            <div className="card" style={{ borderLeft: '4px solid #2563eb' }}>
              <h4 style={{ fontSize: '0.85rem', fontWeight: 800, marginBottom: '0.5rem', color: '#1e40af', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                📍 Recommended Nearby Units
              </h4>
              <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
                Active rescue units ranked by Haversine GPS distance to incident coordinates:
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {nearbyTeams.map((t, idx) => (
                  <div key={t.id} style={{ padding: '0.55rem 0.75rem', background: '#f8fafc', borderRadius: 'var(--radius-sm)', border: '1px solid #e2e8f0', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <div>
                      <span style={{ fontSize: '0.85rem', fontWeight: 700, color: '#0f172a', display: 'block' }}>
                        #{idx + 1} {t.name}
                      </span>
                      <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                        {t.distance_km != null ? `${t.distance_km} km` : 'Station Base'} • ~{t.eta_minutes || 15} mins ETA
                      </span>
                    </div>
                    {isRescueTeam && (
                      <button
                        type="button"
                        style={{ fontSize: '0.72rem', padding: '0.2rem 0.5rem', background: '#eff6ff', color: '#1d4ed8', border: '1px solid #bfdbfe', borderRadius: '4px', cursor: 'pointer', fontWeight: 700 }}
                      >
                        Select
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Assigned Team Card */}
          <div className="card">
            <h4 style={{ fontSize: '0.95rem', fontWeight: 700, marginBottom: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
              Rescue Unit Assigned
            </h4>

            {report.assigned_team ? (
              <div>
                <h3 style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--primary)', marginBottom: '0.35rem' }}>
                  {report.assigned_team.name}
                </h3>
                <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
                  Sector: {report.assigned_team.area_of_operation}
                </p>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-main)' }}>
                  <Phone size={16} color="var(--success)" />
                  <span>{report.assigned_team.contact_phone}</span>
                </div>
              </div>
            ) : (
              <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
                No rescue unit dispatched yet. Pending assignment from command center.
              </p>
            )}
          </div>

          {/* Reporter Contact Meta */}
          <div className="card">
            <h4 style={{ fontSize: '0.95rem', fontWeight: 700, marginBottom: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
              Reporter Details
            </h4>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <div style={{ width: 38, height: 38, borderRadius: '50%', background: '#e2e8f0', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <User size={18} />
              </div>
              <div>
                <p style={{ fontWeight: 700, fontSize: '0.95rem' }}>{report.reporter?.full_name || 'Anonymous Citizen'}</p>
                <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>{report.reporter?.phone || 'Contact on file'}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ReportDetails;
