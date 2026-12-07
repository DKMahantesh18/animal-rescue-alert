import { Check, Phone } from 'lucide-react';
import { getRescueStep } from '../../utils/rescueProgress';

const milestones = [
  { step: 1, label: 'Accepted' },
  { step: 2, label: 'On the Way' },
  { step: 3, label: 'Arrived' },
  { step: 5, label: 'Rescued' },
];

export default function TrackingStatusCard({ status, title, eta, distanceKm, phone, callLabel, estimateNote }) {
  const step = getRescueStep(status);
  const currentStep = step === 4 ? 3 : step;
  const dialNumber = phone?.replace(/[^\d+]/g, '');

  return (
    <section className="tracking-map-status" aria-label="Live rescue status">
      <div className="tracking-map-status__top">
        <div className="tracking-map-status__identity">
          <strong>{title}</strong>
          {estimateNote && <small>{estimateNote}</small>}
        </div>
        {dialNumber && /\d/.test(dialNumber) && (
          <a className="dispatch-call" href={'tel:' + dialNumber}>
            <Phone size={15} aria-hidden="true" /> {callLabel}
          </a>
        )}
      </div>
      <dl className="tracking-map-status__metrics">
        <div><dt>ETA</dt><dd>{step >= 3 ? '0 min' : eta ?? 'Pending'}</dd></div>
        <div><dt>Remaining distance</dt><dd>{step >= 3 ? '0 km' : distanceKm != null ? distanceKm + ' km' : 'Pending'}</dd></div>
      </dl>
      <ol className="tracking-map-status__steps" aria-label="Rescue progress">
        {milestones.map(({ step: milestone, label }) => (
          <li key={label} data-state={currentStep > milestone ? 'done' : currentStep === milestone ? 'current' : 'next'}
            aria-current={currentStep === milestone ? 'step' : undefined}>
            <span aria-hidden="true">{currentStep > milestone ? <Check size={12} /> : null}</span>{label}
          </li>
        ))}
      </ol>
    </section>
  );
}
