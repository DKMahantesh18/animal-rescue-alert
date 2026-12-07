import React from 'react';
import { Marker, Popup } from 'react-leaflet';
import L from 'leaflet';
import { Link } from 'react-router-dom';
import { Navigation, ArrowRight, MapPin } from 'lucide-react';
import { SEVERITY_LEVELS, getReportStatus } from '../../utils/constants';

const createCustomIcon = (severity) => {
  const sevObj = SEVERITY_LEVELS.find((s) => s.value === severity) || SEVERITY_LEVELS[2];
  const color = sevObj.color;

  const svgHtml = `
    <div style="
      background-color: ${color};
      width: 32px;
      height: 32px;
      border-radius: 50%;
      border: 3px solid white;
      box-shadow: 0 4px 10px rgba(0,0,0,0.3);
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      font-size: 14px;
      font-weight: bold;
    ">
      🐾
    </div>
  `;

  return L.divIcon({
    html: svgHtml,
    className: 'custom-leaflet-marker',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -16]
  });
};

const LocationMarker = ({ report, userPosition = null }) => {
  const icon = createCustomIcon(report.severity);
  const statusObj = getReportStatus(report.status);

  // Generate Google Maps Directions URL
  // If userPosition is available, set it as origin; otherwise let Google Maps use device location
  const getDirectionsUrl = () => {
    const dest = `${report.latitude},${report.longitude}`;
    if (userPosition && userPosition.lat != null && userPosition.lng != null) {
      return `https://www.google.com/maps/dir/?api=1&origin=${userPosition.lat},${userPosition.lng}&destination=${dest}&travelmode=driving`;
    }
    return `https://www.google.com/maps/dir/?api=1&destination=${dest}&travelmode=driving`;
  };

  return (
    <Marker position={[report.latitude, report.longitude]} icon={icon}>
      <Popup minWidth={260}>
        <div style={{ padding: '0.25rem' }}>
          {/* Header with Species and Badges */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.4rem', gap: '0.4rem', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.75rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--primary)' }}>
              #{report.id} {report.animal_type}
            </span>
            <div style={{ display: 'flex', gap: '0.3rem', alignItems: 'center' }}>
              <span className={`role-pill severity-${report.severity}`} style={{ fontSize: '0.65rem' }}>
                {report.severity}
              </span>
              <span className={`status-pill ${statusObj.badgeClass}`} style={{ fontSize: '0.65rem' }}>
                {statusObj.label}
              </span>
            </div>
          </div>

          {/* Title */}
          <h4 style={{ fontSize: '0.95rem', fontWeight: 700, margin: '0 0 0.4rem 0', lineHeight: 1.25, color: '#0f172a' }}>
            {report.title}
          </h4>

          {/* Address / Landmark */}
          <p style={{ fontSize: '0.8rem', color: '#64748b', margin: '0 0 0.6rem 0', display: 'flex', alignItems: 'flex-start', gap: '0.3rem' }}>
            <MapPin size={13} style={{ flexShrink: 0, marginTop: 2, color: 'var(--primary)' }} />
            <span>{report.address || `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}`}</span>
          </p>

          {/* Actions: View Details and Get Directions */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid #f1f5f9', paddingTop: '0.5rem', gap: '0.5rem' }}>
            <Link
              to={`/reports/${report.id}`}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.25rem',
                fontSize: '0.78rem',
                fontWeight: 700,
                color: 'var(--primary)',
                textDecoration: 'none'
              }}
            >
              <span>View Case</span>
              <ArrowRight size={13} />
            </Link>

            <a
              href={getDirectionsUrl()}
              target="_blank"
              rel="noopener noreferrer"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.35rem',
                fontSize: '0.75rem',
                fontWeight: 700,
                color: '#1d4ed8',
                background: '#eff6ff',
                border: '1px solid #bfdbfe',
                borderRadius: '4px',
                padding: '0.25rem 0.55rem',
                textDecoration: 'none'
              }}
              title="Open Google Maps driving directions"
            >
              <Navigation size={12} />
              <span>Get Directions</span>
            </a>
          </div>
        </div>
      </Popup>
    </Marker>
  );
};

export default LocationMarker;
