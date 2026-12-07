import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldCheck,
  Users,
  AlertTriangle,
  Phone,
  ArrowRight,
  PlusCircle,
  Clock,
  MapPin,
  CheckCircle2,
  Edit2,
  Compass,
  Navigation,
  Percent,
  TrendingUp,
  Search,
  Filter,
  BarChart2
} from 'lucide-react';
import Loader from '../components/common/Loader';
import Button from '../components/common/Button';
import { rescueService } from '../services/rescueService';
import { reportService } from '../services/reportService';
import { REPORT_STATUSES, ANIMAL_TYPES, getReportStatus } from '../utils/constants';

const Admin = () => {
  const [stats, setStats] = useState(null);
  const [reports, setReports] = useState([]);
  const [teams, setTeams] = useState([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [statusFilter, setStatusFilter] = useState('all');
  const [speciesFilter, setSpeciesFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');

  // New / Edit team modal form
  const [showTeamModal, setShowTeamModal] = useState(false);
  const [editingTeamId, setEditingTeamId] = useState(null);
  const [teamName, setTeamName] = useState('');
  const [teamPhone, setTeamPhone] = useState('');
  const [teamAddress, setTeamAddress] = useState('');
  const [teamDistrict, setTeamDistrict] = useState('');
  const [teamTaluk, setTeamTaluk] = useState('');
  const [teamLatitude, setTeamLatitude] = useState('');
  const [teamLongitude, setTeamLongitude] = useState('');
  const [teamArea, setTeamArea] = useState('');
  const [teamStatus, setTeamStatus] = useState('active');
  const [submittingTeam, setSubmittingTeam] = useState(false);

  const fetchData = async () => {
    try {
      const [statsData, reportsData, teamsData] = await Promise.all([
        rescueService.getDashboardStats().catch(() => null),
        reportService.getReports().catch(() => []),
        rescueService.getTeams().catch(() => [])
      ]);
      if (statsData) setStats(statsData);
      setReports(reportsData || []);
      setTeams(teamsData || []);
    } catch (err) {
      console.error('Failed to load admin dashboard:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const openCreateModal = () => {
    setEditingTeamId(null);
    setTeamName('');
    setTeamPhone('');
    setTeamAddress('');
    setTeamDistrict('Ballari');
    setTeamTaluk('Ballari');
    setTeamLatitude('15.1394');
    setTeamLongitude('76.9214');
    setTeamArea('Ballari Region');
    setTeamStatus('active');
    setShowTeamModal(true);
  };

  const openEditModal = (team) => {
    setEditingTeamId(team.id);
    setTeamName(team.name || '');
    setTeamPhone(team.contact_phone || '');
    setTeamAddress(team.address || '');
    setTeamDistrict(team.district || '');
    setTeamTaluk(team.taluk || '');
    setTeamLatitude(team.latitude != null ? team.latitude.toString() : '');
    setTeamLongitude(team.longitude != null ? team.longitude.toString() : '');
    setTeamArea(team.area_of_operation || '');
    setTeamStatus(team.status || 'active');
    setShowTeamModal(true);
  };

  const handleSaveTeam = async (e) => {
    e.preventDefault();
    if (!teamName || !teamPhone) return;

    setSubmittingTeam(true);
    const payload = {
      name: teamName,
      contact_phone: teamPhone,
      address: teamAddress || null,
      district: teamDistrict || null,
      taluk: teamTaluk || null,
      latitude: teamLatitude ? parseFloat(teamLatitude) : null,
      longitude: teamLongitude ? parseFloat(teamLongitude) : null,
      area_of_operation: teamArea || null,
      status: teamStatus
    };

    try {
      if (editingTeamId) {
        await rescueService.updateTeam(editingTeamId, payload);
      } else {
        await rescueService.createTeam(payload);
      }
      setShowTeamModal(false);
      fetchData();
    } catch (err) {
      alert('Failed to save rescue unit details. Please verify your input.');
    } finally {
      setSubmittingTeam(false);
    }
  };

  const filteredReports = reports.filter((report) => {
    const matchStatus = statusFilter === 'all' || report.status === statusFilter;
    const matchSpecies = speciesFilter === 'all' || (report.animal_type && report.animal_type.toLowerCase() === speciesFilter.toLowerCase());
    const q = searchQuery.trim().toLowerCase();
    const matchSearch =
      !q ||
      (report.title && report.title.toLowerCase().includes(q)) ||
      (report.address && report.address.toLowerCase().includes(q)) ||
      (report.animal_type && report.animal_type.toLowerCase().includes(q)) ||
      (report.id && report.id.toString() === q);
    return matchStatus && matchSpecies && matchSearch;
  });

  if (loading) return <Loader label="Loading Admin Command Portal..." />;

  return (
    <div className="page-container">
      {/* Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '2rem',
          flexWrap: 'wrap',
          gap: '1rem'
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                width: 36,
                height: 36,
                borderRadius: '8px',
                background: 'var(--primary-light)',
                color: 'var(--primary)'
              }}
            >
              <ShieldCheck size={22} />
            </span>
            <h1 style={{ fontSize: '1.75rem', fontWeight: 800, margin: 0 }}>
              Admin Management Portal
            </h1>
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginTop: '0.35rem' }}>
            Master system oversight, emergency dispatch controls, and rescue team location registry.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem' }}>
          <Button variant="primary" icon={PlusCircle} onClick={openCreateModal}>
            Register Rescue Team / NGO
          </Button>
        </div>
      </div>

      {/* Metrics Row */}
      {stats && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
          <div className="card" style={{ borderLeft: '4px solid var(--danger)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Pending
              </span>
              <AlertTriangle size={16} color="var(--danger)" />
            </div>
            <h2 style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--danger)', marginTop: '0.2rem', marginBottom: 0 }}>
              {stats.pending_emergencies}
            </h2>
          </div>

          <div className="card" style={{ borderLeft: '4px solid var(--warning)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                In Progress
              </span>
              <Clock size={16} color="var(--warning)" />
            </div>
            <h2 style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--warning)', marginTop: '0.2rem', marginBottom: 0 }}>
              {stats.in_progress}
            </h2>
          </div>

          <div className="card" style={{ borderLeft: '4px solid var(--success)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Rescued
              </span>
              <CheckCircle2 size={16} color="var(--success)" />
            </div>
            <h2 style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--success)', marginTop: '0.2rem', marginBottom: 0 }}>
              {stats.rescued_count}
            </h2>
          </div>

          <div className="card" style={{ borderLeft: '4px solid var(--primary)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Active Units
              </span>
              <Users size={16} color="var(--primary)" />
            </div>
            <h2 style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--primary)', marginTop: '0.2rem', marginBottom: 0 }}>
              {stats.active_teams}
              <span style={{ fontSize: '0.85rem', fontWeight: 500, color: 'var(--text-muted)' }}>
                /{stats.total_teams || teams.length}
              </span>
            </h2>
          </div>

          <div className="card" style={{ borderLeft: '4px solid #0284c7', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Resolution Rate
              </span>
              <TrendingUp size={16} color="#0284c7" />
            </div>
            <h2 style={{ fontSize: '1.75rem', fontWeight: 800, color: '#0284c7', marginTop: '0.2rem', marginBottom: 0 }}>
              {stats.resolution_rate != null ? stats.resolution_rate : 0}%
            </h2>
          </div>

          <div className="card" style={{ borderLeft: '4px solid #7c3aed', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Citizens & Staff
              </span>
              <ShieldCheck size={16} color="#7c3aed" />
            </div>
            <h2 style={{ fontSize: '1.75rem', fontWeight: 800, color: '#7c3aed', marginTop: '0.2rem', marginBottom: 0 }}>
              {stats.total_users || 0}
            </h2>
          </div>
        </div>
      )}

      {/* Real-time Incident Distribution & Database Analytics */}
      {stats && (stats.species_breakdown || stats.severity_breakdown) && (
        <div className="card" style={{ marginBottom: '2rem', padding: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <h3 style={{ fontSize: '1.05rem', fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <BarChart2 size={18} color="var(--primary)" /> Real-Time Database Analytics
            </h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Live server-side aggregations
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.25rem' }}>
            {stats.species_breakdown && Object.keys(stats.species_breakdown).length > 0 && (
              <div>
                <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
                  Species Breakdown ({Object.keys(stats.species_breakdown).length} reported types)
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                  {Object.entries(stats.species_breakdown).map(([species, count]) => (
                    <span
                      key={species}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.4rem',
                        padding: '0.3rem 0.65rem',
                        borderRadius: '16px',
                        background: '#f1f5f9',
                        fontSize: '0.8rem',
                        fontWeight: 600,
                        color: 'var(--text-main)',
                        border: '1px solid var(--border)'
                      }}
                    >
                      🐾 {species}: <strong style={{ color: 'var(--primary)' }}>{count}</strong>
                    </span>
                  ))}
                </div>
              </div>
            )}

            {stats.severity_breakdown && Object.keys(stats.severity_breakdown).length > 0 && (
              <div>
                <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
                  Severity Distribution
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                  {Object.entries(stats.severity_breakdown).map(([sev, count]) => {
                    const colorMap = {
                      critical: 'var(--danger)',
                      high: '#ea580c',
                      medium: 'var(--warning)',
                      low: 'var(--success)'
                    };
                    const col = colorMap[sev?.toLowerCase()] || 'var(--text-muted)';
                    return (
                      <span
                        key={sev}
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.4rem',
                          padding: '0.3rem 0.65rem',
                          borderRadius: '16px',
                          background: '#f8fafc',
                          fontSize: '0.8rem',
                          fontWeight: 700,
                          color: col,
                          border: `1px solid ${col}`
                        }}
                      >
                        ● {sev?.toUpperCase()}: <strong>{count}</strong>
                      </span>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Main Grid: Incident Oversight & Teams */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 380px', gap: '2rem' }}>
        {/* Incident Management Table */}
        <div className="card" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <h3 style={{ fontSize: '1.2rem', fontWeight: 700, margin: 0 }}>
              All System Distress Reports ({reports.length})
            </h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Real-time synchronization
            </span>
          </div>

          {/* Search and Filters Bar */}
          <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <div style={{ flex: '1 1 200px', position: 'relative' }}>
              <Search size={15} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
              <input
                type="text"
                className="form-input"
                style={{ paddingLeft: '2rem', height: 38, fontSize: '0.85rem' }}
                placeholder="Search report #, title, species, address..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              <select
                className="form-select"
                style={{ height: 38, fontSize: '0.85rem', minWidth: 130 }}
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="all">All Statuses</option>
                {REPORT_STATUSES.map(s => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>

              <select
                className="form-select"
                style={{ height: 38, fontSize: '0.85rem', minWidth: 130 }}
                value={speciesFilter}
                onChange={(e) => setSpeciesFilter(e.target.value)}
              >
                <option value="all">All Species</option>
                {ANIMAL_TYPES.map(item => (
                  <option key={item.value} value={item.value}>{item.label}</option>
                ))}
              </select>

              {(statusFilter !== 'all' || speciesFilter !== 'all' || searchQuery) && (
                <button
                  onClick={() => {
                    setStatusFilter('all');
                    setSpeciesFilter('all');
                    setSearchQuery('');
                  }}
                  className="btn btn-secondary"
                  style={{ height: 38, padding: '0 0.75rem', fontSize: '0.8rem' }}
                >
                  Reset
                </button>
              )}
            </div>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.875rem' }}>
              <thead>
                <tr style={{ borderBottom: '2px solid var(--border)', color: 'var(--text-muted)' }}>
                  <th style={{ padding: '0.75rem 0.5rem' }}>Incident</th>
                  <th style={{ padding: '0.75rem 0.5rem' }}>Species</th>
                  <th style={{ padding: '0.75rem 0.5rem' }}>Severity</th>
                  <th style={{ padding: '0.75rem 0.5rem' }}>Status</th>
                  <th style={{ padding: '0.75rem 0.5rem' }}>Assigned Unit</th>
                  <th style={{ padding: '0.75rem 0.5rem' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.map((report) => {
                  const statusObj = getReportStatus(report.status);
                  const sev = (report.severity || 'medium').toLowerCase();

                  return (
                    <tr key={report.id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.75rem 0.5rem', fontWeight: 700 }}>
                        <Link to={`/reports/${report.id}`} style={{ color: 'var(--primary)' }}>
                          #{report.id} {report.title}
                        </Link>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 400 }}>
                          {report.address || 'No location address'}
                        </div>
                      </td>
                      <td style={{ padding: '0.75rem 0.5rem' }}>{report.animal_type}</td>
                      <td style={{ padding: '0.75rem 0.5rem' }}>
                        <span className={`role-pill severity-${sev}`}>
                          {sev}
                        </span>
                      </td>
                      <td style={{ padding: '0.75rem 0.5rem' }}>
                        <span className={`status-pill ${statusObj.badgeClass}`}>
                          {statusObj.label}
                        </span>
                      </td>
                      <td style={{ padding: '0.75rem 0.5rem', color: report.assigned_team ? 'var(--text-main)' : 'var(--text-muted)' }}>
                        {report.assigned_team?.name || 'Unassigned'}
                      </td>
                      <td style={{ padding: '0.75rem 0.5rem' }}>
                        <div style={{ display: 'flex', gap: '0.4rem' }}>
                          <Link
                            to={`/reports/${report.id}`}
                            className="btn btn-secondary"
                            style={{ padding: '0.3rem 0.6rem', fontSize: '0.78rem' }}
                          >
                            Details <ArrowRight size={12} />
                          </Link>
                          <Link
                            to={`/tracking/${report.id}`}
                            className="btn btn-primary"
                            style={{ padding: '0.3rem 0.5rem', fontSize: '0.78rem' }}
                          >
                            Track
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}

                {filteredReports.length === 0 && (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '2.5rem 1rem', color: 'var(--text-muted)' }}>
                      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.5rem' }}>
                        <Search size={28} style={{ opacity: 0.4 }} />
                        <span>No reports found matching your selected filters.</span>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Registered Rescue Teams / NGOs Management Panel */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <Users color="var(--primary)" size={18} />
                Rescue Teams Network ({teams.length})
              </h3>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              {teams.map((team) => (
                <div key={team.id} style={{ padding: '0.85rem', background: '#f8fafc', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                    <span style={{ fontWeight: 800, fontSize: '0.925rem', color: 'var(--text-main)' }}>{team.name}</span>
                    <span className={`status-pill ${team.status === 'active' ? 'status-rescued' : 'status-closed'}`} style={{ fontSize: '0.7rem' }}>
                      {team.status?.toUpperCase()}
                    </span>
                  </div>

                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', display: 'flex', flexDirection: 'column', gap: '0.25rem', marginBottom: '0.6rem' }}>
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <Phone size={13} color="var(--success)" /> {team.contact_phone}
                    </span>
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <MapPin size={13} color="var(--primary)" /> {team.address || 'Address on file'}
                    </span>
                    {(team.district || team.taluk) && (
                      <span style={{ fontSize: '0.75rem', color: '#475569' }}>
                        📍 {team.taluk ? `${team.taluk}, ` : ''}{team.district || ''}
                      </span>
                    )}
                    {team.latitude != null && team.longitude != null && (
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        GPS Base: {team.latitude.toFixed(4)}, {team.longitude.toFixed(4)}
                      </span>
                    )}
                  </div>

                  <button
                    onClick={() => openEditModal(team)}
                    className="btn btn-secondary"
                    style={{ width: '100%', padding: '0.35rem', fontSize: '0.78rem', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.3rem' }}
                  >
                    <Edit2 size={12} />
                    <span>Edit Team & Location</span>
                  </button>
                </div>
              ))}

              {teams.length === 0 && (
                <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                  No operational units registered yet.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Modal for Registering / Editing Rescue Team */}
      {showTeamModal && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0,0,0,0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: '1rem',
            overflowY: 'auto'
          }}
        >
          <div className="card" style={{ width: '100%', maxWidth: 520, padding: '1.75rem', maxHeight: '90vh', overflowY: 'auto' }}>
            <h3 style={{ fontSize: '1.3rem', fontWeight: 800, marginBottom: '0.35rem' }}>
              {editingTeamId ? 'Edit Rescue Team Details' : 'Register Rescue Team / NGO'}
            </h3>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
              Configure operational sector and accurate GPS coordinates for geographic dispatching.
            </p>

            <form onSubmit={handleSaveTeam}>
              <div className="form-group">
                <label className="form-label">Team / NGO Name *</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. Hospet Animal Protection Force"
                  value={teamName}
                  onChange={(e) => setTeamName(e.target.value)}
                  required
                />
              </div>

              <div className="form-group">
                <label className="form-label">Contact Emergency Hotline *</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. +91 9845012345"
                  value={teamPhone}
                  onChange={(e) => setTeamPhone(e.target.value)}
                  required
                />
              </div>

              <div className="form-group">
                <label className="form-label">Physical Address / Headquarters</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. College Circle, Hosapete"
                  value={teamAddress}
                  onChange={(e) => setTeamAddress(e.target.value)}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">District</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. Vijayanagara / Ballari"
                    value={teamDistrict}
                    onChange={(e) => setTeamDistrict(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Taluk / City</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. Hosapete / Siruguppa"
                    value={teamTaluk}
                    onChange={(e) => setTeamTaluk(e.target.value)}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">Base Latitude (GPS)</label>
                  <input
                    type="number"
                    step="any"
                    className="form-input"
                    placeholder="e.g. 15.2689"
                    value={teamLatitude}
                    onChange={(e) => setTeamLatitude(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Base Longitude (GPS)</label>
                  <input
                    type="number"
                    step="any"
                    className="form-input"
                    placeholder="e.g. 76.3909"
                    value={teamLongitude}
                    onChange={(e) => setTeamLongitude(e.target.value)}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">Operating Jurisdiction Zone</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. Hosapete & Hampi Region"
                    value={teamArea}
                    onChange={(e) => setTeamArea(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Status</label>
                  <select
                    className="form-select"
                    value={teamStatus}
                    onChange={(e) => setTeamStatus(e.target.value)}
                  >
                    <option value="active">Active</option>
                    <option value="busy">Busy</option>
                    <option value="offline">Offline</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1.5rem' }}>
                <Button type="button" variant="secondary" onClick={() => setShowTeamModal(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" loading={submittingTeam}>
                  {editingTeamId ? 'Save Changes' : 'Register Unit'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default Admin;
