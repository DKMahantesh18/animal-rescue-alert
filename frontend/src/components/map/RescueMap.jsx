import React, { useEffect, useState, useCallback, useRef } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import LocationMarker from './LocationMarker';
import { DEFAULT_MAP_ZOOM, SEVERITY_LEVELS } from '../../utils/constants';
import { AlertCircle, Navigation, Crosshair, Layers, Info } from 'lucide-react';

// Custom User Location Icon (Pulsing Blue Ring Beacon)
const userLocationIcon = L.divIcon({
  html: `
    <div style="
      position: relative;
      width: 24px;
      height: 24px;
    ">
      <div style="
        position: absolute;
        inset: -6px;
        border-radius: 50%;
        background-color: rgba(37, 99, 235, 0.35);
        animation: pulse-ring 2s cubic-bezier(0.455, 0.03, 0.515, 0.955) infinite;
      "></div>
      <div style="
        position: relative;
        background-color: #2563eb;
        width: 24px;
        height: 24px;
        border-radius: 50%;
        border: 3px solid white;
        box-shadow: 0 2px 8px rgba(0,0,0,0.35);
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 11px;
      ">
        📍
      </div>
    </div>
  `,
  className: 'custom-user-marker',
  iconSize: [24, 24],
  iconAnchor: [12, 12],
  popupAnchor: [0, -14]
});

// Custom Selected Pin Icon (Green Target Pin)
const selectedPinIcon = L.divIcon({
  html: `
    <div style="
      background-color: #059669;
      width: 32px;
      height: 32px;
      border-radius: 50%;
      border: 3px solid white;
      box-shadow: 0 4px 12px rgba(5, 150, 105, 0.45);
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      font-size: 15px;
    ">
      📌
    </div>
  `,
  className: 'custom-pin-marker',
  iconSize: [32, 32],
  iconAnchor: [16, 16],
  popupAnchor: [0, -16]
});

/**
 * Click handler hook for interactive map location selection.
 */
const ClickPicker = ({ onSelectLocation }) => {
  useMapEvents({
    click(e) {
      if (onSelectLocation) {
        onSelectLocation({
          lat: parseFloat(e.latlng.lat.toFixed(6)),
          lng: parseFloat(e.latlng.lng.toFixed(6))
        });
      }
    }
  });
  return null;
};

/**
 * Recenter / My Location control button rendered inside Leaflet container.
 */
const RecenterControl = ({ userPosition, onFetchLocation }) => {
  const map = useMap();

  const handleRecenter = () => {
    if (userPosition) {
      map.flyTo([userPosition.lat, userPosition.lng], 15, { duration: 1.2 });
    } else if (onFetchLocation) {
      onFetchLocation((pos) => {
        if (pos) {
          map.flyTo([pos.lat, pos.lng], 15, { duration: 1.2 });
        }
      });
    }
  };

  return (
    <div style={{
      position: 'absolute',
      top: 14,
      right: 14,
      zIndex: 1000,
      pointerEvents: 'auto'
    }}>
      <button
        type="button"
        onClick={handleRecenter}
        title="Recenter Map on My Location"
        style={{
          background: 'white',
          border: '1px solid #cbd5e1',
          borderRadius: 'var(--radius-full)',
          padding: '0.45rem 0.85rem',
          boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          gap: '0.35rem',
          fontSize: '0.8rem',
          fontWeight: 700,
          color: '#1e293b',
          transition: 'all 0.2s ease'
        }}
        onMouseEnter={(e) => { e.currentTarget.style.background = '#f8fafc'; }}
        onMouseLeave={(e) => { e.currentTarget.style.background = 'white'; }}
      >
        <Crosshair size={14} color="#2563eb" />
        <span>My Location</span>
      </button>
    </div>
  );
};

/**
 * Inner controller that dynamically bounds/centers the map view:
 *  1. If valid report markers exist, centers or fits bounds to show the animal incident(s).
 *  2. Preserves animal location as primary focus without pulling away when device GPS resolves.
 *  3. Otherwise centers on selectedLocation or safe neutral default.
 */
const MapAutoCenter = ({ reports, userPosition, selectedLocation, center, zoom }) => {
  const map = useMap();
  const initializedRef = useRef(false);

  useEffect(() => {
    if (selectedLocation && selectedLocation.lat != null && selectedLocation.lng != null) {
      map.setView([selectedLocation.lat, selectedLocation.lng], 15);
      return;
    }

    const validReports = reports.filter(
      (r) => r.latitude != null && r.longitude != null &&
             !isNaN(r.latitude) && !isNaN(r.longitude) &&
             Math.abs(r.latitude) <= 90 && Math.abs(r.longitude) <= 180
    );

    // If explicit center was passed and viewing single report, keep strictly on incident
    if (center && validReports.length <= 1) {
      map.setView(center, zoom || 15);
      return;
    }

    if (validReports.length === 1) {
      map.setView([validReports[0].latitude, validReports[0].longitude], zoom || 15);
      return;
    }

    if (validReports.length > 1) {
      const bounds = L.latLngBounds(
        validReports.map((r) => [r.latitude, r.longitude])
      );
      map.fitBounds(bounds, { padding: [50, 50], maxZoom: 16 });
      return;
    }

    // Only if no reports exist and user position is available for initial view
    if (userPosition && !initializedRef.current) {
      map.setView([userPosition.lat, userPosition.lng], zoom || DEFAULT_MAP_ZOOM || 14);
      initializedRef.current = true;
    }
  }, [map, reports, userPosition, selectedLocation, center, zoom]);

  return null;
};

const RescueMap = ({
  reports = [],
  center,
  zoom,
  selectable = false,
  selectedLocation = null,
  onSelectLocation = null,
  height = '100%'
}) => {
  const [userPosition, setUserPosition] = useState(null);
  const [geoError, setGeoError] = useState(null);
  const [geoAttempted, setGeoAttempted] = useState(false);
  const [showLegend, setShowLegend] = useState(true);

  // Request browser geolocation once on mount
  const requestLocation = useCallback((callback = null) => {
    if (!navigator.geolocation) {
      setGeoError('Geolocation is not supported by your browser.');
      setGeoAttempted(true);
      if (callback) callback(null);
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const coords = {
          lat: position.coords.latitude,
          lng: position.coords.longitude
        };
        setUserPosition(coords);
        setGeoError(null);
        setGeoAttempted(true);
        if (callback) callback(coords);
      },
      (err) => {
        let msg = 'Unable to detect your location.';
        if (err.code === 1) {
          msg = 'Location permission denied. Map will center on reported animal locations.';
        } else if (err.code === 2) {
          msg = 'Location unavailable. Map will center on reported animal locations.';
        } else if (err.code === 3) {
          msg = 'Location request timed out. Map will center on reported animal locations.';
        }
        setGeoError(msg);
        setGeoAttempted(true);
        if (callback) callback(null);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  }, []);

  useEffect(() => {
    requestLocation();
  }, [requestLocation]);

  // Filter reports with valid coordinates for rendering markers
  const validReports = reports.filter(
    (r) => r.latitude != null && r.longitude != null &&
           !isNaN(r.latitude) && !isNaN(r.longitude) &&
           Math.abs(r.latitude) <= 90 && Math.abs(r.longitude) <= 180
  );

  // Determine initial center
  const initialCenter = center
    ? center
    : selectedLocation && selectedLocation.lat != null && selectedLocation.lng != null
      ? [selectedLocation.lat, selectedLocation.lng]
      : validReports.length > 0
        ? [validReports[0].latitude, validReports[0].longitude]
        : userPosition
          ? [userPosition.lat, userPosition.lng]
          : [20.5937, 78.9629]; // Safe neutral center (never hardcoded Newark NJ)

  const initialZoom = zoom || DEFAULT_MAP_ZOOM || (validReports.length > 0 ? 12 : 5);

  return (
    <div style={{ width: '100%', height, borderRadius: 'var(--radius-md)', overflow: 'hidden', position: 'relative' }}>
      {/* Location warning banner — shown when permission is denied or unavailable */}
      {geoAttempted && geoError && (
        <div style={{
          position: 'absolute',
          top: 10,
          left: '50%',
          transform: 'translateX(-50%)',
          zIndex: 1000,
          background: 'rgba(255, 251, 235, 0.95)',
          backdropFilter: 'blur(4px)',
          color: '#b45309',
          border: '1px solid #fde68a',
          borderRadius: 'var(--radius-full)',
          padding: '0.4rem 1rem',
          fontSize: '0.78rem',
          fontWeight: 600,
          display: 'flex',
          alignItems: 'center',
          gap: '0.45rem',
          maxWidth: '92%',
          boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
        }}>
          <AlertCircle size={14} color="#d97706" />
          <span>{geoError}</span>
        </div>
      )}

      {/* Empty State Banner — shown when no valid reports exist */}
      {validReports.length === 0 && (
        <div style={{
          position: 'absolute',
          top: geoAttempted && geoError ? 50 : 12,
          left: '50%',
          transform: 'translateX(-50%)',
          zIndex: 1000,
          background: 'rgba(248, 250, 252, 0.92)',
          backdropFilter: 'blur(4px)',
          color: '#475569',
          border: '1px solid #cbd5e1',
          borderRadius: 'var(--radius-full)',
          padding: '0.4rem 1rem',
          fontSize: '0.8rem',
          fontWeight: 600,
          boxShadow: '0 2px 8px rgba(0,0,0,0.08)',
          display: 'flex',
          alignItems: 'center',
          gap: '0.4rem'
        }}>
          <Info size={14} color="#64748b" />
          <span>No animal reports with valid locations yet.</span>
        </div>
      )}

      {/* Selectable click instruction hint */}
      {selectable && (
        <div style={{
          position: 'absolute',
          bottom: 12,
          left: '50%',
          transform: 'translateX(-50%)',
          zIndex: 1000,
          background: 'rgba(15, 23, 42, 0.85)',
          color: 'white',
          borderRadius: 'var(--radius-full)',
          padding: '0.35rem 0.9rem',
          fontSize: '0.75rem',
          fontWeight: 600,
          boxShadow: '0 2px 8px rgba(0,0,0,0.2)'
        }}>
          💡 Click anywhere on the map to set incident location
        </div>
      )}

      {/* Floating Map Legend */}
      <div style={{
        position: 'absolute',
        bottom: 12,
        left: 12,
        zIndex: 1000,
        background: 'rgba(255, 255, 255, 0.95)',
        backdropFilter: 'blur(4px)',
        border: '1px solid #cbd5e1',
        borderRadius: 'var(--radius-sm)',
        padding: '0.5rem 0.75rem',
        boxShadow: '0 2px 10px rgba(0,0,0,0.1)',
        fontSize: '0.72rem',
        maxWidth: 220
      }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
          <span style={{ fontWeight: 800, color: '#1e293b', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            Map Legend
          </span>
          <button
            onClick={() => setShowLegend(!showLegend)}
            style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: '0.7rem', color: '#64748b', padding: 0 }}
          >
            {showLegend ? 'Hide' : 'Show'}
          </button>
        </div>

        {showLegend && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <span style={{ display: 'inline-block', width: 10, height: 10, borderRadius: '50%', background: '#2563eb', border: '1.5px solid white', boxShadow: '0 0 0 1.5px #2563eb' }}></span>
              <span style={{ color: '#334155', fontWeight: 600 }}>Your Location</span>
            </div>
            {SEVERITY_LEVELS.map((s) => (
              <div key={s.value} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <span style={{ display: 'inline-block', width: 10, height: 10, borderRadius: '50%', background: s.color }}></span>
                <span style={{ color: '#475569' }}>{s.label}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <MapContainer
        center={initialCenter}
        zoom={initialZoom}
        scrollWheelZoom={true}
        style={{ width: '100%', height: '100%', minHeight: 380 }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapAutoCenter
          reports={validReports}
          userPosition={userPosition}
          selectedLocation={selectedLocation}
          center={center}
          zoom={zoom}
        />

        {/* My Location Button Control */}
        <RecenterControl userPosition={userPosition} onFetchLocation={requestLocation} />

        {selectable && <ClickPicker onSelectLocation={onSelectLocation} />}

        {/* Citizen's Location Marker (Distinct Style) */}
        {userPosition && (
          <Marker position={[userPosition.lat, userPosition.lng]} icon={userLocationIcon}>
            <Popup minWidth={180}>
              <div style={{ padding: '0.25rem', textAlign: 'center' }}>
                <div style={{ display: 'inline-block', background: '#dbeafe', color: '#1e40af', padding: '0.15rem 0.45rem', borderRadius: 4, fontSize: '0.72rem', fontWeight: 800, marginBottom: '0.25rem' }}>
                  📍 YOUR LOCATION
                </div>
                <div style={{ fontSize: '0.78rem', color: '#475569', fontWeight: 600 }}>
                  {userPosition.lat.toFixed(5)}, {userPosition.lng.toFixed(5)}
                </div>
                <div style={{ fontSize: '0.7rem', color: '#94a3b8', marginTop: '0.2rem' }}>
                  Browser GPS Satellite Fix
                </div>
              </div>
            </Popup>
          </Marker>
        )}

        {/* Interactive Selected Location Pin (if selectable) */}
        {selectedLocation && selectedLocation.lat != null && selectedLocation.lng != null && (
          <Marker position={[selectedLocation.lat, selectedLocation.lng]} icon={selectedPinIcon}>
            <Popup minWidth={180}>
              <div style={{ padding: '0.25rem', textAlign: 'center' }}>
                <div style={{ display: 'inline-block', background: '#d1fae5', color: '#065f46', padding: '0.15rem 0.45rem', borderRadius: 4, fontSize: '0.72rem', fontWeight: 800, marginBottom: '0.25rem' }}>
                  📌 SELECTED INCIDENT PIN
                </div>
                <div style={{ fontSize: '0.78rem', color: '#475569', fontWeight: 600 }}>
                  {selectedLocation.lat.toFixed(5)}, {selectedLocation.lng.toFixed(5)}
                </div>
              </div>
            </Popup>
          </Marker>
        )}

        {/* Real Animal Rescue Distress Markers */}
        {validReports.map((report) => (
          <LocationMarker key={report.id} report={report} userPosition={userPosition} />
        ))}
      </MapContainer>
    </div>
  );
};

export default RescueMap;
