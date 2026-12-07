import React from 'react';

const Loader = ({ label = 'Loading data...' }) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '3rem 1rem' }}>
      <div className="loader-spinner"></div>
      <p style={{ marginTop: '0.85rem', color: 'var(--text-muted)', fontSize: '0.9rem', fontWeight: 600 }}>{label}</p>
    </div>
  );
};

export default Loader;
