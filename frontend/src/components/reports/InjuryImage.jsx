import React, { useLayoutEffect, useRef } from 'react';

const LABEL_GAP = 3;

const clamp = (value, max) => Math.min(Math.max(0, value), max);

const findLabelTop = (top, maxTop, height, neighbors) => {
  const candidates = [top, 0, maxTop];
  for (const neighbor of neighbors) {
    candidates.push(neighbor.top - height - LABEL_GAP, neighbor.bottom + LABEL_GAP);
  }
  return candidates
    .filter((candidate) => candidate >= 0 && candidate <= maxTop)
    .sort((a, b) => Math.abs(a - top) - Math.abs(b - top))
    .find((candidate) => neighbors.every(({ top: start, bottom }) => (
      candidate + height + LABEL_GAP <= start || candidate >= bottom + LABEL_GAP
    )));
};

const InjuryImage = ({ src, detections }) => {
  const imageRef = useRef(null);
  const overlayRef = useRef(null);

  useLayoutEffect(() => {
    const image = imageRef.current;
    const overlay = overlayRef.current;
    const layoutLabels = () => {
      const { width, height } = image.getBoundingClientRect();
      overlay.style.width = `${width}px`;
      overlay.style.height = `${height}px`;

      const labels = Array.from(overlay.querySelectorAll('[data-injury-label]'));
      const measured = labels.map((label) => label.getBoundingClientRect());
      const placed = [];
      labels.forEach((label, index) => {
        const { width: labelWidth, height: labelHeight } = measured[index];
        const maxTop = height - labelHeight;
        const left = clamp(Number(label.dataset.x) * width, Math.max(0, width - labelWidth));
        const right = left + labelWidth;
        const neighbors = placed.filter((other) => (
          left < other.right + LABEL_GAP && right + LABEL_GAP > other.left
        ));
        const preferredTop = clamp(Number(label.dataset.y) * height - labelHeight - LABEL_GAP, maxTop);
        const top = findLabelTop(preferredTop, maxTop, labelHeight, neighbors);

        // The legend lists every detection, including those that cannot fit on the photo.
        label.style.visibility = top === undefined || labelWidth > width ? 'hidden' : 'visible';
        if (label.style.visibility === 'hidden') return;
        label.style.left = `${left}px`;
        label.style.top = `${top}px`;
        placed.push({ left, right, top, bottom: top + labelHeight });
      });
    };

    layoutLabels();
    const observer = new ResizeObserver(layoutLabels);
    observer.observe(image);
    return () => observer.disconnect();
  }, [src, detections]);

  return (
    <div style={{
      position: 'relative',
      borderRadius: 'var(--radius-sm)',
      overflow: 'hidden',
      border: '1px solid var(--border)',
      background: '#090d16',
      lineHeight: 0,
    }}>
      <img
        ref={imageRef}
        src={src}
        alt="Incident Preview"
        style={{ display: 'block', maxWidth: '100%', maxHeight: '380px', margin: '0 auto' }}
      />
      <div ref={overlayRef} aria-hidden="true" style={{
        position: 'absolute', top: 0, left: '50%', transform: 'translateX(-50%)', pointerEvents: 'none', overflow: 'hidden',
      }}>
        {detections.map(({ box, meta }, index) => (
          <div key={index} style={{
            position: 'absolute', left: `${box.x1 * 100}%`, top: `${box.y1 * 100}%`,
            width: `${box.width * 100}%`, height: `${box.height * 100}%`,
            border: `2px solid ${meta.color}`, backgroundColor: meta.bg, boxSizing: 'border-box',
          }} />
        ))}
        {detections.map(({ box, meta, confidenceDisplay }, index) => (
          <span key={index} data-injury-label data-x={box.x1} data-y={box.y1} style={{
            position: 'absolute', visibility: 'hidden', backgroundColor: meta.color, color: '#fff',
            fontSize: '0.68rem', fontWeight: 800, padding: '2px 6px', borderRadius: '3px',
            width: 'max-content', maxWidth: '100%', boxSizing: 'border-box', overflowWrap: 'anywhere',
            boxShadow: '0 2px 4px rgba(0,0,0,0.4)', letterSpacing: '0.4px', lineHeight: 1.2,
          }}>
            {meta.label} ({confidenceDisplay}%)
          </span>
        ))}
      </div>
    </div>
  );
};

export default InjuryImage;
