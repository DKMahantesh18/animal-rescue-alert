import React, { useState, useEffect } from 'react';
import { useParams, useLocation, Link } from 'react-router-dom';
import { Ambulance, ArrowLeft, ChevronDown, Flag, MapPin, PawPrint, Radio, RefreshCw, ShieldCheck } from 'lucide-react';
import LiveTrackingMap from '../components/map/LiveTrackingMap';
import TrackingStatusCard from '../components/map/TrackingStatusCard';
import RescueTimeline from '../components/reports/RescueTimeline';
import Loader from '../components/common/Loader';
import { useAuth } from '../context/AuthContext';
import { useRescueTracking } from '../hooks/useRescueTracking';
import { formatRelativeTime, parseUtcDate } from '../utils/constants';
import { canOpenLiveRescue, getRescueStep, rememberLiveRescue } from '../utils/rescueProgress';
import './RescueTracking.css';

const milestones = [
  { label: 'Reported', title: 'Searching for rescue team…', text: 'This page updates automatically when a nearby team accepts.', icon: PawPrint },
  { label: 'Assigned', title: 'Rescue Team Assigned', text: 'A team has accepted the case and is preparing to respond.', icon: ShieldCheck },
  { label: 'On the way', title: 'On the Way to You', text: 'Follow the rescue vehicle as it heads to the incident.', icon: Ambulance },
  { label: 'Arrived', title: 'Arrived at Location', text: 'The team has checked in at the incident location.', icon: MapPin },
  { label: 'In care', title: 'Rescue in progress', text: 'The rescue team is attending to the animal.', icon: Radio },
  { label: 'Rescued', title: 'Animal Rescued', text: 'The rescue team has closed the case.', icon: Flag },
];

const RescueTracking = ({ embedded = false }) => {
  const { id } = useParams();
  const { state } = useLocation();
  const { user, isRescueTeam } = useAuth();
  const [routeInfo, setRouteInfo] = useState({ distanceKm: null, etaMinutes: null, isRoadRoute: false });
  const [now, setNow] = useState(Date.now);
  const { trackingData, loading, error, refreshing, wsConnected, isOnline, fetchTracking } = useRescueTracking(id);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    setRouteInfo({ distanceKm: null, etaMinutes: null, isRoadRoute: false });
  }, [id]);

  const step = getRescueStep(trackingData?.status);
  const isAssigned = trackingData?.team_id != null;
  const done = step === milestones.length - 1;
  const current = milestones[step];
  const StageIcon = current.icon;
  const reportPath = `/reports/${id}`;
  const ownDetails = `${reportPath}?details=1`;
  const backTo = !embedded && state?.from === reportPath ? ownDetails
    : state?.from === '/home' ? '/home'
      : isRescueTeam ? '/my-rescue-requests' : '/my-reports';
  const backLabel = backTo === ownDetails ? 'Report details' : backTo === '/home' ? 'Home' : 'My cases';

  useEffect(() => {
    if (!isRescueTeam && trackingData && String(trackingData.report_id) === id
        && canOpenLiveRescue(trackingData.status, trackingData.team_id)) {
      rememberLiveRescue(user?.id, trackingData);
    }
  }, [id, isRescueTeam, trackingData, user?.id]);

  if (loading || (trackingData && String(trackingData.report_id) !== id)) {
    return <Loader label="Opening your rescue map…" />;
  }

  if (error || !trackingData) {
    return (
      <section className="tracking-error page-container">
        <h1>Tracking unavailable</h1>
        <p>{error || 'This rescue case could not be opened.'}</p>
        <Link to={backTo} className="btn btn-primary">Back to {backLabel.toLowerCase()}</Link>
      </section>
    );
  }

  const lastFix = parseUtcDate(trackingData.last_location_update);
  const fixAge = lastFix ? Math.max(0, now - lastFix.getTime()) : null;
  const freshFix = fixAge !== null && fixAge < 35000;
  const teamName = trackingData.team_name || 'Rescue team';
  const distance = routeInfo.distanceKm ?? trackingData.distance_km;
  const eta = routeInfo.etaMinutes ?? trackingData.eta_minutes;
  const seconds = eta != null && step === 2 && lastFix
    ? Math.max(1, (routeInfo.etaSeconds ?? eta * 60) - Math.floor(Math.min(fixAge, 35000) / 1000))
    : null;
  const liveEta = seconds != null
    ? `${Math.floor(seconds / 60)} min ${String(seconds % 60).padStart(2, '0')} sec`
    : `${eta} min`;
  const showEstimate = step > 0 && step < 3 && eta != null;
  const etaSource = trackingData.location_is_demo && showEstimate ? 'Demo estimate' : showEstimate
    ? !lastFix ? 'From rescue base' : freshFix ? (routeInfo.isRoadRoute ? 'Road estimate' : 'Approximate') : 'From last location'
    : step === 0 ? 'Waiting for a team' : step === 1 ? 'Awaiting route' : '';
  const connectionLabel = !isOnline ? 'Offline' : wsConnected ? 'Live sync' : 'Checking for updates';
  const gpsLabel = trackingData.location_is_demo ? 'Simulated vehicle position'
    : done ? 'GPS sharing has ended'
    : !isAssigned ? 'GPS will appear after assignment'
      : !lastFix ? 'Waiting for the rescue team to share GPS'
        : freshFix ? `GPS updated ${formatRelativeTime(trackingData.last_location_update)}`
          : 'Showing the last known vehicle location';

  return (
    <div className="dispatch-tracker citizen-tracker">
      <header className="dispatch-tracker__header">
        <div className="dispatch-tracker__header-inner">
          <Link to={backTo} className="dispatch-back" aria-label={`Back to ${backLabel}`}>
            <ArrowLeft size={20} aria-hidden="true" />
          </Link>
          <div className="dispatch-tracker__identity">
            <span>RescueAlert · Case #{trackingData.report_id}</span>
            <h1>{trackingData.title}</h1>
          </div>
          <span className="dispatch-connection" data-live={isOnline && wsConnected}>
            <Radio size={14} aria-hidden="true" />
            {connectionLabel}
          </span>
          <button type="button" className="dispatch-refresh" aria-label="Refresh tracking" disabled={refreshing} onClick={() => fetchTracking(false)}>
            <RefreshCw size={17} aria-hidden="true" />
          </button>
        </div>
      </header>

      <div className="dispatch-layout">
        <section className="dispatch-map" aria-label="Map of the rescue route">
          <LiveTrackingMap
            variant="dispatch"
            animalLat={trackingData.animal_latitude}
            animalLng={trackingData.animal_longitude}
            animalTitle={trackingData.title}
            animalAddress={trackingData.animal_address}
            vehicleLat={isAssigned ? trackingData.team_latitude : null}
            vehicleLng={isAssigned ? trackingData.team_longitude : null}
            vehicleAccuracy={trackingData.team_accuracy}
            isDemo={trackingData.location_is_demo}
            sharedRoute={trackingData.route ?? null}
            teamName={lastFix ? teamName : `${teamName} base`}
            height="100%"
            onRouteUpdate={setRouteInfo}
            statusCard={<TrackingStatusCard status={trackingData.status}
              title={isAssigned ? teamName : 'Searching for rescue team…'}
              eta={showEstimate ? liveEta : null} distanceKm={distance} phone={trackingData.team_phone}
              callLabel="Call Rescue Team" estimateNote={etaSource} />}
          />
        </section>

        <section className="dispatch-sheet" aria-label="Rescue progress">
          <div className="dispatch-sheet__stage" aria-live="polite">
            <div className="dispatch-sheet__stage-icon"><StageIcon size={25} aria-hidden="true" /></div>
            <div>
              <h2 className="dispatch-status-badge">{current.title}</h2>
              <p>{current.text}</p>
            </div>
          </div>

          <div className="dispatch-sheet__details">
            <div className="dispatch-detail">
              <MapPin size={19} aria-hidden="true" />
              <div><span>Incident location</span><strong>{trackingData.animal_address || 'Pinned on the map'}</strong></div>
            </div>
            <p className="dispatch-fix"><Radio size={15} aria-hidden="true" /> {gpsLabel}
              {lastFix && !done && trackingData.team_accuracy != null && <span>±{Math.round(trackingData.team_accuracy)} m</span>}
            </p>
          </div>

          <details className="dispatch-history">
            <summary>Rescue history <ChevronDown size={16} aria-hidden="true" /></summary>
            <RescueTimeline reportId={id} />
          </details>
          <Link to={ownDetails} className="dispatch-report-link">View full report</Link>
        </section>
      </div>
    </div>
  );
};

export default RescueTracking;
