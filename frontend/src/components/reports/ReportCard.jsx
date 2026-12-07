import React from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Calendar, AlertTriangle, ArrowRight } from 'lucide-react';
import { getReportStatus } from '../../utils/constants';

const ReportCard = ({ report }) => {
  const statusObj = getReportStatus(report.status);
  const sev = (report.severity || 'medium').toLowerCase();
  const formattedDate = new Date(report.created_at).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });

  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', height: '100%', position: 'relative' }}>
      {report.photo_url ? (
        <div style={{ width: '100%', height: 180, borderRadius: 'var(--radius-sm)', overflow: 'hidden', marginBottom: '1rem', backgroundColor: '#e2e8f0' }}>
          <img
            src={report.photo_url}
            alt={report.title}
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
            onError={(e) => { e.target.style.display = 'none'; }}
          />
        </div>
      ) : (
        <div style={{ width: '100%', height: 140, borderRadius: 'var(--radius-sm)', backgroundColor: '#f1f5f9', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: '1rem', color: 'var(--text-muted)' }}>
          <AlertTriangle size={36} />
        </div>
      )}

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem' }}>
        <span className={`status-pill ${statusObj.badgeClass}`}>
          {statusObj.label}
        </span>
        <span className={`role-pill severity-${sev}`}>
          {sev.toUpperCase()}
        </span>
      </div>

      <h3 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.5rem', color: 'var(--text-main)', lineHeight: 1.3 }}>
        {report.title}
      </h3>

      <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', marginBottom: '1rem', flexGrow: 1, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
        {report.description}
      </p>

      <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.825rem', color: 'var(--text-muted)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
          <MapPin size={14} color="var(--primary)" />
          <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            {report.address || `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}`}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <Calendar size={14} />
            <span>{formattedDate}</span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Link to={`/reports/${report.id}`} style={{ color: 'var(--text-muted)', fontWeight: 600, fontSize: '0.8rem', display: 'inline-flex', alignItems: 'center', gap: '0.2rem' }}>
              <span>Details</span>
              <ArrowRight size={13} />
            </Link>

            <Link
              to={`/tracking/${report.id}`}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.3rem',
                padding: '0.25rem 0.6rem',
                borderRadius: 'var(--radius-sm)',
                background: '#eff6ff',
                color: '#1d4ed8',
                fontWeight: 700,
                fontSize: '0.78rem',
                textDecoration: 'none',
                border: '1px solid #bfdbfe'
              }}
            >
              <span>🛰️ Live Track</span>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ReportCard;
