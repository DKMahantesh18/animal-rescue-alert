import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { ArrowLeft, Radio } from 'lucide-react';
import LiveTrackingMap from '../components/map/LiveTrackingMap';
import TrackingStatusCard from '../components/map/TrackingStatusCard';
import Button from '../components/common/Button';
import Loader from '../components/common/Loader';
import { useRescueGps } from '../context/RescueGpsContext';
import { useRescueTracking } from '../hooks/useRescueTracking';
import { rescueService } from '../services/rescueService';
import { calculateExactDistanceKm } from '../utils/constants';
import { getRescueStep } from '../utils/rescueProgress';
import {
  ARRIVAL_RADIUS_KM, createMotionPath, createTrackingRoute, positionAlongMotion, projectOntoRoute, remainingRouteCoordinates,
} from '../utils/trackingRoute';
import './RescueTracking.css';

const actions = [
  { status: 'on_the_way', label: 'On the Way', from: 1 },
  { status: 'arrived', label: 'Arrived', from: 2 },
  { status: 'rescued', label: 'Rescue Completed', from: 3 },
];

export default function RescueNavigation() {
  const { id } = useParams();
  const { state } = useLocation();
  return <RescueNavigationMission key={id} id={id} demoStartAt={state?.demoStartAt} />;
}

function RescueNavigationMission({ id, demoStartAt }) {
  const { trackingData, loading, error, wsConnected, isOnline, fetchTracking } = useRescueTracking(id);
  const { missions, start, stop } = useRescueGps();
  const [metrics, setMetrics] = useState({});
  const [savingStatus, setSavingStatus] = useState(null);
  const [actionError, setActionError] = useState('');
  const [simulating, setSimulating] = useState(false);
  const [scheduledDemo, setScheduledDemo] = useState(() => demoStartAt > Date.now() ? demoStartAt : null);
  const [simulationFinished, setSimulationFinished] = useState(false);
  const simulation = useRef(null);
  const data = trackingData;
  const step = getRescueStep(data?.status);
  const canManage = data?.can_manage && data.team_id != null;
  const active = canManage && step > 0 && step < 5;
  const gps = missions[id];
  const vehicleLat = scheduledDemo ? data?.team_base_latitude ?? data?.team_latitude : data?.team_latitude;
  const vehicleLng = scheduledDemo ? data?.team_base_longitude ?? data?.team_longitude : data?.team_longitude;
  const hasVehicle = Number.isFinite(vehicleLat) && Number.isFinite(vehicleLng);

  const cancelSimulation = useCallback(() => {
    if (simulation.current) {
      simulation.current.controller.abort();
      clearTimeout(simulation.current.timer);
      simulation.current = null;
    }
  }, []);

  useEffect(() => cancelSimulation, [cancelSimulation]);

  useEffect(() => {
    if (active && scheduledDemo) stop(id);
    if (active && !simulating && !scheduledDemo) start(id);
    if (canManage && step === 5) {
      cancelSimulation();
      setSimulating(false);
      setScheduledDemo(null);
      stop(id);
    }
  }, [active, canManage, cancelSimulation, id, scheduledDemo, simulating, start, step, stop]);

  const publishRoute = useCallback(async (route, signal) => {
    await rescueService.updateRescueRoute(id, route, signal);
    await fetchTracking(true);
  }, [fetchTracking, id]);

  const startSimulation = useCallback((snapshot, vehicle) => {
    setActionError('');
    const destination = [snapshot.animal_latitude, snapshot.animal_longitude];
    const road = createTrackingRoute(id, snapshot.route);
    const nearDestination = calculateExactDistanceKm(...vehicle, ...destination) < ARRIVAL_RADIUS_KM;
    const origin = nearDestination && road ? road.coordinates[0] : vehicle;
    if (nearDestination && !road) {
      setActionError('The vehicle is already at the emergency pin. Open a case with a route to test movement.');
      return;
    }
    const projection = road && projectOntoRoute(road, origin);
    const path = createMotionPath(remainingRouteCoordinates(road, projection, origin, destination));
    if (!path.distances.at(-1)) return;

    stop(id);
    setSimulationFinished(false);
    setSimulating(true);
    const run = { controller: new AbortController(), timer: null };
    simulation.current = run;
    const drive = async (index) => {
      if (run.controller.signal.aborted) return;
      const [latitude, longitude] = positionAlongMotion(path, index / 16);
      try {
        await rescueService.updateRescueLocation(id, {
          latitude, longitude, timestamp: new Date().toISOString(), is_demo: true,
        }, run.controller.signal);
        if (run.controller.signal.aborted) return;
        if (index < 16) run.timer = setTimeout(() => void drive(index + 1), 1800);
        else setSimulationFinished(true);
      } catch (requestError) {
        if (!run.controller.signal.aborted) {
          setActionError(requestError.response?.data?.detail || 'Could not send the simulated location.');
        }
      }
    };
    void drive(0);
  }, [id, stop]);

  useEffect(() => {
    if (!active || !scheduledDemo || !hasVehicle) return;
    const timer = setTimeout(() => {
      setScheduledDemo(null);
      startSimulation(data, [vehicleLat, vehicleLng]);
    }, Math.max(0, scheduledDemo - Date.now()));
    return () => clearTimeout(timer);
  }, [active, data, hasVehicle, scheduledDemo, startSimulation, vehicleLat, vehicleLng]);

  const toggleSimulation = () => {
    if (scheduledDemo || simulating) {
      setActionError('');
      cancelSimulation();
      setScheduledDemo(null);
      setSimulating(false);
    } else if (hasVehicle) {
      startSimulation(data, [vehicleLat, vehicleLng]);
    }
  };

  const updateStatus = async (status) => {
    setSavingStatus(status);
    setActionError('');
    try {
      await rescueService.updateRescueStatus(id, status);
      if (status === 'rescued') {
        cancelSimulation();
        setSimulating(false);
        stop(id);
      }
      await fetchTracking(true);
    } catch (requestError) {
      setActionError(requestError.response?.data?.detail || 'Could not update the rescue status. Try again.');
    } finally {
      setSavingStatus(null);
    }
  };

  if (loading) return <Loader label="Opening rescue navigation…" />;
  if (error || !data || !canManage) {
    return (
      <section className="tracking-error page-container">
        <h1>Rescue navigation unavailable</h1>
        <p>{error || 'Navigation is available to the assigned rescue unit.'}</p>
        <Link className="btn btn-primary" to="/my-rescue-requests">My Rescue Requests</Link>
      </section>
    );
  }

  const eta = metrics.etaMinutes ?? data.eta_minutes;
  const distance = metrics.distanceKm ?? data.distance_km;

  return (
    <div className="dispatch-tracker rescue-navigation">
      <header className="dispatch-tracker__header">
        <div className="dispatch-tracker__header-inner">
          <Link to="/my-rescue-requests" className="dispatch-back" aria-label="Back to My Rescue Requests">
            <ArrowLeft size={20} />
          </Link>
          <div className="dispatch-tracker__identity">
            <span>Rescue navigation · Case #{data.report_id}</span>
            <h1>{data.title}</h1>
          </div>
          <span className="dispatch-connection" data-live={isOnline && wsConnected}>
            <Radio size={14} />{!isOnline ? 'Offline' : wsConnected ? 'Live sync' : 'Checking for updates'}
          </span>
        </div>
      </header>

      <section className="dispatch-map" aria-label="Route to animal emergency">
        <LiveTrackingMap
          variant="dispatch"
          height="100%"
          animalLat={data.animal_latitude}
          animalLng={data.animal_longitude}
          animalTitle={data.title}
          animalAddress={data.animal_address}
          vehicleLat={vehicleLat}
          vehicleLng={vehicleLng}
          vehicleAccuracy={data.team_accuracy}
          isDemo={data.location_is_demo}
          teamName={data.team_name}
          sharedRoute={data.route ?? null}
          publishRoute={active ? publishRoute : undefined}
          onRouteUpdate={setMetrics}
          statusCard={<TrackingStatusCard status={data.status} title={data.animal_address || 'Emergency location'}
            eta={eta != null ? eta + ' min' : null} distanceKm={distance} phone={data.reporter_phone}
            callLabel="Call Reporter" estimateNote={step < 3 && distance != null && !metrics.isRoadRoute ? 'Approximate estimate' : null} />}
        />
      </section>

      <section className="rescue-navigation__actions" aria-label="Rescue actions">
        {active && (
          <div className="rescue-navigation__buttons">
            <Button variant="secondary" onClick={toggleSimulation} disabled={!hasVehicle && !scheduledDemo} aria-pressed={simulating || Boolean(scheduledDemo)}>
              {scheduledDemo ? 'Cancel Scheduled Demo' : simulating ? 'Stop Simulation' : 'Simulate Movement'}
            </Button>
            {!scheduledDemo && !simulating && !gps?.active && <Button variant="secondary" onClick={() => start(id)}>Share Live GPS</Button>}
            {actions.map(({ status, label, from }) => (
              <Button key={status} variant="primary" loading={savingStatus === status}
                disabled={savingStatus !== null || (step !== from && !(status === 'rescued' && step === 4))}
                onClick={() => updateStatus(status)}>
                {label}
              </Button>
            ))}
          </div>
        )}
        {scheduledDemo && <p role="status">Demo scheduled to start in 10 seconds.</p>}
        {simulationFinished && simulating && <p role="status">Simulation reached the emergency pin.</p>}
        {actionError && <p role="alert">{actionError}</p>}
        {active && !simulating && gps?.error && <p role="alert">{gps.error}</p>}
      </section>
    </div>
  );
}
