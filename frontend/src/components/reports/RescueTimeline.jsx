import React, { useEffect, useState } from 'react';
import {
  Clock,
  ShieldCheck,
  Car,
  MapPin,
  Activity,
  HeartHandshake,
  CheckCircle2,
  AlertCircle,
  User,
  Calendar
} from 'lucide-react';
import { reportService } from '../../services/reportService';
import { formatRelativeTime, parseUtcDate } from '../../utils/constants';

const statusIconMap = {
  reported: { icon: Clock, color: '#3b82f6', bg: '#eff6ff' },
  pending: { icon: Clock, color: '#3b82f6', bg: '#eff6ff' },
  accepted: { icon: ShieldCheck, color: '#6366f1', bg: '#eef2ff' },
  assigned: { icon: ShieldCheck, color: '#6366f1', bg: '#eef2ff' },
  on_the_way: { icon: Car, color: '#f59e0b', bg: '#fffbeb' },
  arrived: { icon: MapPin, color: '#0ea5e9', bg: '#f0f9ff' },
  rescue_in_progress: { icon: Activity, color: '#ec4899', bg: '#fdf2f8' },
  rescued: { icon: HeartHandshake, color: '#10b981', bg: '#ecfdf5' },
  completed: { icon: CheckCircle2, color: '#059669', bg: '#f0fdf4' }
};

const getEventConfig = (status) => {
  const norm = (status || '').toLowerCase().replace(/[\s-]/g, '_');
  return statusIconMap[norm] || { icon: Activity, color: '#64748b', bg: '#f8fafc' };
};

const RescueTimeline = ({ reportId, initialTimeline = null }) => {
  const [timeline, setTimeline] = useState(initialTimeline || []);
  const [loading, setLoading] = useState(!initialTimeline);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!reportId) return;

    let isMounted = true;
    const fetchTimeline = async () => {
      try {
        const data = await reportService.getTimeline(reportId);
        if (isMounted) {
          setTimeline(data);
          setError(null);
        }
      } catch (err) {
        if (isMounted) {
          setError('Failed to load rescue timeline.');
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    fetchTimeline();
    const interval = setInterval(fetchTimeline, 12000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [reportId]);

  if (loading) {
    return (
      <div style={{ padding: '1rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
        Loading rescue timeline...
      </div>
    );
  }

  if (error && timeline.length === 0) {
    return (
      <div style={{ padding: '0.75rem', background: '#fef2f2', color: '#b91c1c', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
        <AlertCircle size={14} />
        <span>{error}</span>
      </div>
    );
  }

  if (timeline.length === 0) {
    return (
      <div style={{ padding: '1rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
        No timeline events logged yet.
      </div>
    );
  }

  return (
    <div style={{ position: 'relative', paddingLeft: '1.75rem', margin: '0.5rem 0' }}>
      {/* Continuous Vertical Tracking Line */}
      <div
        style={{
          position: 'absolute',
          top: 14,
          bottom: 14,
          left: 11,
          width: 2,
          backgroundColor: '#e2e8f0',
          zIndex: 1
        }}
      />

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        {timeline.map((event, index) => {
          const isLatest = index === timeline.length - 1;
          const { icon: Icon, color, bg } = getEventConfig(event.status);
          const dateObj = parseUtcDate(event.created_at) || new Date(event.created_at);
          const dateStr = dateObj.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
          const timeStr = dateObj.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });

          return (
            <div key={event.id || index} style={{ position: 'relative', zIndex: 2 }}>
              {/* Event Marker Node */}
              <div
                style={{
                  position: 'absolute',
                  left: -28,
                  top: 2,
                  width: 24,
                  height: 24,
                  borderRadius: '50%',
                  backgroundColor: bg,
                  border: `2px solid ${color}`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  boxShadow: isLatest ? `0 0 0 3px ${color}33` : 'none',
                  transition: 'all 0.3s ease'
                }}
              >
                <Icon size={12} color={color} />
              </div>

              {/* Event Content Card */}
              <div
                style={{
                  background: isLatest ? '#f8fafc' : 'transparent',
                  border: isLatest ? '1px solid #cbd5e1' : '1px solid transparent',
                  borderRadius: 'var(--radius-sm)',
                  padding: isLatest ? '0.6rem 0.85rem' : '0.2rem 0',
                  transition: 'background 0.2s ease'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <span style={{ fontSize: '0.9rem', fontWeight: 700, color: '#0f172a' }}>
                      {event.title}
                    </span>
                    {isLatest && (
                      <span
                        style={{
                          fontSize: '0.65rem',
                          fontWeight: 800,
                          textTransform: 'uppercase',
                          background: `${color}15`,
                          color: color,
                          padding: '0.1rem 0.4rem',
                          borderRadius: 'var(--radius-full)'
                        }}
                      >
                        Current Stage
                      </span>
                    )}
                  </div>

                  <span style={{ fontSize: '0.75rem', color: '#64748b', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                    <Calendar size={11} />
                    {dateStr} at {timeStr}
                  </span>
                </div>

                {event.description && (
                  <p style={{ fontSize: '0.825rem', color: '#475569', margin: '0.25rem 0 0.35rem 0', lineHeight: 1.4 }}>
                    {event.description}
                  </p>
                )}

                {event.actor_name && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontSize: '0.72rem', color: '#64748b' }}>
                    <User size={11} />
                    <span>Updated by: <strong>{event.actor_name}</strong></span>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default RescueTimeline;
