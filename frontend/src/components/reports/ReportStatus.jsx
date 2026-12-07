import React from 'react';
import { Clock, ShieldCheck, Car, MapPin, Activity, HeartHandshake, CheckCircle2 } from 'lucide-react';

const ReportStatus = ({ currentStatus }) => {
  const steps = [
    { key: 'pending', label: 'Reported', icon: Clock },
    { key: 'accepted', label: 'Accepted', icon: ShieldCheck },
    { key: 'on_the_way', label: 'On The Way', icon: Car },
    { key: 'arrived', label: 'Arrived', icon: MapPin },
    { key: 'rescue_in_progress', label: 'In Progress', icon: Activity },
    { key: 'rescued', label: 'Rescued', icon: HeartHandshake },
    { key: 'completed', label: 'Completed', icon: CheckCircle2 }
  ];

  // Normalize aliases to step keys
  const normalizeStatus = (st) => {
    if (!st) return 'pending';
    const s = st.toLowerCase().trim();
    if (['pending', 'pending_dispatch'].includes(s)) return 'pending';
    if (['accepted', 'assigned'].includes(s)) return 'accepted';
    if (['on_the_way', 'ontheway', 'en_route', 'enroute'].includes(s)) return 'on_the_way';
    if (['arrived'].includes(s)) return 'arrived';
    if (['rescue_in_progress', 'in_progress'].includes(s)) return 'rescue_in_progress';
    if (['rescued', 'animal_rescued'].includes(s)) return 'rescued';
    if (['completed', 'closed'].includes(s)) return 'completed';
    return s;
  };

  const normalized = normalizeStatus(currentStatus);
  const currentIdx = steps.findIndex(s => s.key === normalized);
  const activeIdx = currentIdx !== -1 ? currentIdx : 0;

  return (
    <div style={{ margin: '1.5rem 0', width: '100%', overflowX: 'auto', paddingBottom: '0.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', position: 'relative', minWidth: 540 }}>
        {/* Background line */}
        <div
          style={{
            position: 'absolute',
            top: '20px',
            left: '5%',
            right: '5%',
            height: '3px',
            backgroundColor: 'var(--border)',
            zIndex: 1
          }}
        />
        
        {steps.map((step, idx) => {
          const Icon = step.icon;
          const isDone = idx <= activeIdx;
          const isCurrent = idx === activeIdx;

          return (
            <div
              key={step.key}
              style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                zIndex: 2,
                flex: 1
              }}
            >
              <div
                style={{
                  width: 40,
                  height: 40,
                  borderRadius: '50%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: isDone ? (isCurrent ? 'var(--primary)' : 'var(--success)') : 'white',
                  color: isDone ? 'white' : 'var(--text-muted)',
                  border: `2px solid ${isDone ? 'transparent' : 'var(--border)'}`,
                  boxShadow: isCurrent ? '0 0 0 4px rgba(37, 99, 235, 0.25)' : 'none',
                  transition: 'all 0.3s ease'
                }}
              >
                <Icon size={18} />
              </div>
              <span
                style={{
                  marginTop: '0.5rem',
                  fontSize: '0.75rem',
                  fontWeight: isCurrent ? 800 : 600,
                  color: isCurrent ? 'var(--primary)' : isDone ? 'var(--text-main)' : 'var(--text-muted)',
                  textAlign: 'center',
                  whiteSpace: 'nowrap'
                }}
              >
                {step.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ReportStatus;
