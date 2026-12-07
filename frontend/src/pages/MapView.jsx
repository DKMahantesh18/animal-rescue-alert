import React, { useState, useEffect } from 'react';
import { Filter, RefreshCw } from 'lucide-react';
import RescueMap from '../components/map/RescueMap';
import Loader from '../components/common/Loader';
import { reportService } from '../services/reportService';
import { ANIMAL_TYPES, SEVERITY_LEVELS } from '../utils/constants';

const MapView = () => {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  const [animalFilter, setAnimalFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const fetchReports = async () => {
    setLoading(true);
    try {
      const data = await reportService.getReports({
        animal_type: animalFilter,
        severity: severityFilter,
        status: statusFilter
      });
      setReports(data);
    } catch (err) {
      console.error('Failed to load map markers:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [animalFilter, severityFilter, statusFilter]);

  return (
    <div className="page-container" style={{ paddingBottom: '1rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.6rem', fontWeight: 800 }}>Live Emergency GIS Map</h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
            Real-time geospatial visualization of active animal distress alerts.
          </p>
        </div>

        {/* Filter Controls Bar */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Filter size={16} color="var(--text-muted)" />
            <select
              className="form-select"
              value={animalFilter}
              onChange={(e) => setAnimalFilter(e.target.value)}
              style={{ width: 'auto', padding: '0.45rem 0.75rem', fontSize: '0.85rem' }}
            >
              <option value="">All Species</option>
              {ANIMAL_TYPES.map(t => (
                <option key={t.value} value={t.value}>{t.label}</option>
              ))}
            </select>
          </div>

          <select
            className="form-select"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            style={{ width: 'auto', padding: '0.45rem 0.75rem', fontSize: '0.85rem' }}
          >
            <option value="">All Urgency Levels</option>
            {SEVERITY_LEVELS.map(s => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>

          <button
            onClick={fetchReports}
            className="btn btn-secondary"
            style={{ padding: '0.45rem 0.85rem', fontSize: '0.85rem' }}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      <div className="card" style={{ padding: '0.5rem', height: 'calc(100vh - 220px)', minHeight: 500 }}>
        {loading ? (
          <Loader label="Updating map location pins..." />
        ) : (
          <RescueMap reports={reports} />
        )}
      </div>
    </div>
  );
};

export default MapView;
