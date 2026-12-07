import React, { useEffect, useRef } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline, ZoomControl, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Crosshair, Navigation } from 'lucide-react';
import { calculateExactDistanceKm } from '../../utils/constants';
import { useTrackingRoute } from '../../hooks/useTrackingRoute';
import { ARRIVAL_RADIUS_KM, positionAlongMotion, projectOntoRoute, remainingRouteCoordinates, vehicleMotionPath } from '../../utils/trackingRoute';

const EMPTY_LINE = [];

// Keep Leaflet container crisp after collapse/expand or screen rotation
const MapResizeHandler = () => {
  const map = useMap();

  useEffect(() => {
    if (!map) return;
    const container = map.getContainer();
    const timer = setTimeout(() => map.invalidateSize(), 120);
    let observer = null;
    if (typeof ResizeObserver !== 'undefined' && container) {
      observer = new ResizeObserver(() => {
        map.invalidateSize();
      });
      observer.observe(container);
    }
    return () => {
      clearTimeout(timer);
      if (observer) observer.disconnect();
    };
  }, [map]);

  return null;
};

function fitTrackingView(map, animalPos, vehiclePos, routeCoords, dispatch, animate = true) {
  if (!animalPos) return;
  const animal = [animalPos.lat, animalPos.lng];
  if (!vehiclePos) {
    map.setView(animal, 15, { animate });
    return;
  }

  const vehicle = [vehiclePos.lat, vehiclePos.lng];
  const hasRoute = routeCoords?.length > 1;
  if (!hasRoute && calculateExactDistanceKm(...animal, ...vehicle) < 0.025) {
    map.setView(animal, 16, { animate });
    return;
  }

  const bounds = L.latLngBounds(hasRoute ? [...routeCoords, animal, vehicle] : [animal, vehicle]);
  const statusHeight = map.getContainer().parentElement?.querySelector('.tracking-map-status')?.offsetHeight ?? 0;
  const padding = dispatch
    ? { paddingTopLeft: [44, 56], paddingBottomRight: [44, Math.max(62, statusHeight + 32)] }
    : { padding: [50, 50] };
  map.fitBounds(bounds, { ...padding, maxZoom: 16, animate });
}

// Fit on the first fix, when the route appears or leaves the viewport, and when the tracker resizes.
const MapBoundsController = ({ animalPos, vehiclePos, routeCoords, dispatch }) => {
  const map = useMap();
  const fittedAnimalKeyRef = useRef('');
  const fittedWithVehicleRef = useRef(false);
  const fittedWithRouteRef = useRef(false);

  useEffect(() => {
    if (!map || !animalPos) return;

    const animalKey = `${animalPos.lat.toFixed(4)},${animalPos.lng.toFixed(4)}`;
    if (fittedAnimalKeyRef.current !== animalKey) {
      fittedAnimalKeyRef.current = animalKey;
      fittedWithVehicleRef.current = false;
      fittedWithRouteRef.current = false;
    }

    const hasRoute = Boolean(routeCoords && routeCoords.length > 1);
    if (animalPos && vehiclePos) {
      const needInitialVehicleFit = !fittedWithVehicleRef.current;
      const needRouteFit = hasRoute && !fittedWithRouteRef.current;
      const vehicleOutOfBounds =
        fittedWithVehicleRef.current &&
        map.getBounds &&
        !map.getBounds().pad(-0.08).contains([vehiclePos.lat, vehiclePos.lng]);

      if (needInitialVehicleFit || needRouteFit || vehicleOutOfBounds) {
        fitTrackingView(map, animalPos, vehiclePos, routeCoords, dispatch);
        fittedWithVehicleRef.current = true;
        if (hasRoute) fittedWithRouteRef.current = true;
      }
    } else if (animalPos && fittedAnimalKeyRef.current && !fittedWithVehicleRef.current && !fittedWithRouteRef.current) {
      map.setView([animalPos.lat, animalPos.lng], 15);
    }
  }, [map, animalPos, vehiclePos, routeCoords, dispatch]);

  useEffect(() => {
    if (!dispatch) return;
    const handleResize = () => fitTrackingView(map, animalPos, vehiclePos, routeCoords, dispatch, false);
    map.on('resize', handleResize);
    return () => map.off('resize', handleResize);
  }, [map, animalPos, vehiclePos, routeCoords, dispatch]);

  return null;
};

// Fit Route control button
const FitRouteControl = ({ animalPos, vehiclePos, routeCoords, dispatch, hasStatusCard }) => {
  const map = useMap();

  const handleFit = () => fitTrackingView(map, animalPos, vehiclePos, routeCoords, dispatch);

  return (
    <div style={{
      position: 'absolute',
      top: !dispatch || hasStatusCard ? 12 : undefined,
      bottom: dispatch && !hasStatusCard ? 34 : undefined,
      right: hasStatusCard ? undefined : 12,
      left: hasStatusCard ? 12 : undefined,
      zIndex: 1000,
      pointerEvents: 'auto'
    }}>
      <button
        type="button"
        onClick={handleFit}
        title="Fit route in view"
        aria-label="Fit route in view"
        style={{
          background: 'white',
          border: '1px solid #cbd5e1',
          borderRadius: '9999px',
          padding: dispatch ? '0.68rem' : '0.4rem 0.75rem',
          boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          gap: '0.35rem',
          fontSize: '0.78rem',
          fontWeight: 700,
          color: '#1e293b'
        }}
      >
        <Crosshair size={dispatch ? 19 : 13} color={dispatch ? '#186b47' : '#2563eb'} />
        {!dispatch && <span>Fit Route</span>}
      </button>
    </div>
  );
};

// Redraw the remaining route with the marker so the line starts at the displayed position.
const MovingVehicleRoute = ({ position, destination, route, isRoadRoute, icon, teamName, accuracy, dispatch, routeColor }) => {
  const markerRef = useRef(null);
  const routeRef = useRef(null);
  const casingRef = useRef(null);
  const initialPosition = useRef(position);
  const currentLatLngRef = useRef(position);

  useEffect(() => {
    const start = currentLatLngRef.current;
    const end = position;
    const draw = (point) => {
      markerRef.current?.setLatLng(point);
      currentLatLngRef.current = point;
      const projection = route && projectOntoRoute(route, point);
      const remaining = calculateExactDistanceKm(...point, ...destination) < ARRIVAL_RADIUS_KM ? EMPTY_LINE
        : remainingRouteCoordinates(route, projection, point, destination);
      routeRef.current?.setLatLngs(remaining);
      casingRef.current?.setLatLngs(remaining);
    };
    if (calculateExactDistanceKm(...start, ...end) < 0.001 || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      draw(end);
      return;
    }

    const motion = vehicleMotionPath(start, end, route);
    const durationMs = 1100;
    const startTime = performance.now();
    let frame;

    const step = (now) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / durationMs);
      draw(positionAlongMotion(motion, t * t * (3 - 2 * t)));
      if (t < 1) {
        frame = requestAnimationFrame(step);
      }
    };

    draw(start);
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [position[0], position[1], destination[0], destination[1], route]);

  return (
    <>
      <Polyline ref={casingRef} positions={EMPTY_LINE} interactive={false} pathOptions={{
        color: dispatch ? '#e6f9e8' : '#1e40af', weight: dispatch ? 9 : 7,
        opacity: isRoadRoute ? (dispatch ? 0.78 : 0.3) : 0,
      }} />
      <Polyline ref={routeRef} positions={EMPTY_LINE} interactive={false} pathOptions={{
        color: routeColor, weight: isRoadRoute ? (dispatch ? 5.5 : 4.5) : 3.5,
        opacity: 0.9, dashArray: isRoadRoute ? undefined : '8, 8', lineCap: 'round', lineJoin: 'round',
      }} />
      <Marker ref={markerRef} position={initialPosition.current} icon={icon} zIndexOffset={600}>
        <Popup minWidth={220}>
          <div style={{ padding: '0.25rem' }}>
            <div style={{ display: 'inline-block', background: '#dbeafe', color: '#1d4ed8', padding: '0.2rem 0.5rem', borderRadius: 4, fontSize: '0.75rem', fontWeight: 800, marginBottom: '0.3rem' }}>
              🚑 RESCUE VEHICLE
            </div>
            <h4 style={{ margin: '0 0 0.3rem 0', fontSize: '0.95rem', fontWeight: 700 }}>{teamName}</h4>
            <p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>
              {position[0].toFixed(5)}, {position[1].toFixed(5)}
              {accuracy != null ? ` (±${Math.round(accuracy)}m)` : ''}
            </p>
          </div>
        </Popup>
      </Marker>
    </>
  );
};

// Custom Marker Icons
const animalIcon = L.divIcon({
  html: `
    <div style="
      background-color: #dc2626;
      width: 38px;
      height: 38px;
      border-radius: 50%;
      border: 3px solid white;
      box-shadow: 0 4px 12px rgba(220, 38, 38, 0.45);
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      font-size: 18px;
    ">
      🐾
    </div>
  `,
  className: 'custom-animal-marker',
  iconSize: [38, 38],
  iconAnchor: [19, 19],
  popupAnchor: [0, -19]
});

const vehicleIcon = L.divIcon({
  html: `
    <div style="
      background-color: #2563eb;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      border: 3px solid white;
      box-shadow: 0 4px 14px rgba(37, 99, 235, 0.5);
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      font-size: 20px;
    ">
      🚑
    </div>
  `,
  className: 'custom-vehicle-marker',
  iconSize: [40, 40],
  iconAnchor: [20, 20],
  popupAnchor: [0, -20]
});

const dispatchAnimalIcon = L.divIcon({
  html: '<span class="dispatch-pin dispatch-pin--incident" aria-hidden="true">🐾</span>',
  className: 'custom-animal-marker',
  iconSize: [40, 40],
  iconAnchor: [20, 20],
  popupAnchor: [0, -20]
});

const dispatchVehicleIcon = L.divIcon({
  html: '<span class="dispatch-pin dispatch-pin--vehicle" aria-hidden="true">🚑</span>',
  className: 'custom-vehicle-marker',
  iconSize: [44, 44],
  iconAnchor: [22, 22],
  popupAnchor: [0, -22]
});

const LiveTrackingMap = ({
  animalLat,
  animalLng,
  animalTitle = 'Distressed Animal',
  animalAddress = '',
  vehicleLat,
  vehicleLng,
  vehicleAccuracy = null,
  isDemo = false,
  teamName = 'Rescue Unit',
  sharedRoute,
  publishRoute,
  statusCard,
  variant,
  height = 420,
  onRouteUpdate = null
}) => {
  const dispatch = variant === 'dispatch';
  const routeColor = dispatch ? '#137746' : '#2563eb';
  const hasAnimal = animalLat != null && animalLng != null && !isNaN(animalLat) && !isNaN(animalLng);
  const hasVehicle = vehicleLat != null && vehicleLng != null && !isNaN(vehicleLat) && !isNaN(vehicleLng);

  const { route, projection, distanceKm: displayDistance, etaMinutes: displayEta, etaSeconds, isRoadRoute, atSameSpot: isAtSameSpot } =
    useTrackingRoute(animalLat, animalLng, vehicleLat, vehicleLng, vehicleAccuracy, isDemo, sharedRoute, publishRoute);
  const onRouteUpdateRef = useRef(onRouteUpdate);
  onRouteUpdateRef.current = onRouteUpdate;

  useEffect(() => {
    onRouteUpdateRef.current?.({ distanceKm: displayDistance, etaMinutes: displayEta, etaSeconds, isRoadRoute, atSameSpot: isAtSameSpot });
  }, [displayDistance, displayEta, etaSeconds, isRoadRoute, isAtSameSpot]);

  if (!hasAnimal) {
    return (
      <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#f8fafc', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', color: 'var(--text-muted)' }}>
        Location coordinates unavailable for this case.
      </div>
    );
  }

  const center = [animalLat, animalLng];
  const animalPos = { lat: animalLat, lng: animalLng };
  const vehiclePos = hasVehicle ? { lat: vehicleLat, lng: vehicleLng } : null;
  const routeCoords = isRoadRoute
    ? remainingRouteCoordinates(route, projection, [vehicleLat, vehicleLng], center)
    : null;

  return (
    <div style={{ width: '100%', height, borderRadius: dispatch ? 0 : 'var(--radius-md)', overflow: 'hidden', position: 'relative', border: dispatch ? 0 : '1px solid var(--border)' }}>
      {isDemo && (
        <span style={{ position: 'absolute', top: 12, left: '50%', transform: 'translateX(-50%)', zIndex: 1000, padding: '0.25rem 0.65rem', background: '#fffbeb', color: '#92400e', borderRadius: 8, fontSize: '0.8rem', fontWeight: 700 }}>
          Demo route
        </span>
      )}
      {/* Live Road Distance & ETA Map Overlay */}
      {!dispatch && hasVehicle && displayDistance != null && (
        <div
          style={{
            position: 'absolute',
            bottom: 12,
            left: 12,
            zIndex: 1000,
            background: 'rgba(255, 255, 255, 0.95)',
            backdropFilter: 'blur(4px)',
            border: '1px solid #cbd5e1',
            borderRadius: 'var(--radius-sm)',
            padding: '0.4rem 0.75rem',
            boxShadow: '0 2px 10px rgba(0,0,0,0.14)',
            display: 'flex',
            alignItems: 'center',
            gap: '0.6rem',
            fontSize: '0.78rem',
            fontWeight: 700,
            color: '#0f172a'
          }}
        >
          <Navigation size={13} color="#2563eb" />
          {isAtSameSpot ? (
            <span style={{ color: '#047857' }}>
              GPS pin near incident {vehicleAccuracy != null ? `(±${Math.round(vehicleAccuracy)} m accuracy)` : '(< 25 m)'}
            </span>
          ) : (
            <>
              <span>{displayDistance} km</span>
              <span style={{ color: '#059669' }}>~{displayEta ?? 1} min ETA</span>
              <span style={{ fontSize: '0.68rem', color: '#64748b', fontWeight: 600 }}>
                {isRoadRoute ? '• Road Route' : '• Approx.'}
              </span>
            </>
          )}
        </div>
      )}

      <MapContainer
        center={center}
        zoom={15}
        zoomControl={!dispatch}
        scrollWheelZoom={true}
        style={{ width: '100%', height: '100%' }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapResizeHandler />
        <MapBoundsController animalPos={animalPos} vehiclePos={vehiclePos} routeCoords={routeCoords} dispatch={dispatch} />
        {dispatch && <ZoomControl position="topright" />}
        <FitRouteControl animalPos={animalPos} vehiclePos={vehiclePos} routeCoords={routeCoords} dispatch={dispatch} hasStatusCard={Boolean(statusCard)} />

        {/* Fixed Red Animal Incident Marker */}
        <Marker position={[animalLat, animalLng]} icon={dispatch ? dispatchAnimalIcon : animalIcon} zIndexOffset={400}>
          <Popup minWidth={220}>
            <div style={{ padding: '0.25rem' }}>
              <div style={{ display: 'inline-block', background: '#fee2e2', color: '#b91c1c', padding: '0.2rem 0.5rem', borderRadius: 4, fontSize: '0.75rem', fontWeight: 800, marginBottom: '0.3rem' }}>
                📍 INCIDENT LOCATION (FIXED)
              </div>
              <h4 style={{ margin: '0 0 0.3rem 0', fontSize: '0.95rem', fontWeight: 700 }}>{animalTitle}</h4>
              <p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>
                {animalAddress || `${animalLat.toFixed(5)}, ${animalLng.toFixed(5)}`}
              </p>
            </div>
          </Popup>
        </Marker>

        {hasVehicle && (
          <MovingVehicleRoute
            position={[vehicleLat, vehicleLng]}
            destination={center}
            route={route}
            isRoadRoute={isRoadRoute}
            icon={dispatch ? dispatchVehicleIcon : vehicleIcon}
            teamName={teamName}
            accuracy={vehicleAccuracy}
            dispatch={dispatch}
            routeColor={routeColor}
          />
        )}
      </MapContainer>
      {statusCard}
    </div>
  );
};

export default LiveTrackingMap;
