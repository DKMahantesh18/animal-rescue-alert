import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  ShieldAlert,
  Users,
  HeartHandshake,
  Phone,
  PlusCircle,
  MapPin,
  Navigation,
  Clock,
  AlertTriangle,
  CheckCircle2,
  Car,
  Compass,
  Sparkles,
  RefreshCw,
  ExternalLink,
  Radio,
  Edit2,
  MessageSquare
} from 'lucide-react';
import Loader from '../components/common/Loader';
import Button from '../components/common/Button';
import LiveTrackingMap from '../components/map/LiveTrackingMap';
import TrackingStatusCard from '../components/map/TrackingStatusCard';
import { rescueService } from '../services/rescueService';
import { trackingSocketUrl } from '../services/api';
import { useRescueGps } from '../context/RescueGpsContext';
import { useAuth } from '../context/AuthContext';
import { useRescueTracking } from '../hooks/useRescueTracking';
import {
  getReportStatus,
  calculateDistanceKm,
  calculateExactDistanceKm,
  calculateEta,
  formatRelativeTime,
  parseUtcDate
} from '../utils/constants';
import './RescueTracking.css';

const COMPLETED_STATUSES = ['animal_rescued', 'rescued', 'completed', 'closed'];
const STATUS_STEP_ORDER = {
  pending: 0,
  pending_dispatch: 0,
  accepted: 1,
  assigned: 1,
  on_the_way: 2,
  ontheway: 2,
  en_route: 2,
  arrived: 3,
  rescue_in_progress: 4,
  in_progress: 4,
  rescued: 5,
  animal_rescued: 5,
  completed: 6,
  closed: 6
};

function DashboardMissionMap({ reportId, status, eta, distance, address, ...mapProps }) {
  const { trackingData, fetchTracking } = useRescueTracking(reportId);
  const publishRoute = useCallback(async (route, signal) => {
    await rescueService.updateRescueRoute(reportId, route, signal);
    await fetchTracking(true);
  }, [fetchTracking, reportId]);

  return (
    <div className="dispatch-map dispatch-map--dashboard">
      <LiveTrackingMap {...mapProps} variant="dispatch" height="100%" animalAddress={address}
        sharedRoute={trackingData?.route ?? null} publishRoute={trackingData?.can_manage ? publishRoute : undefined}
        statusCard={<TrackingStatusCard status={status} title={address || 'Emergency location'}
          eta={eta != null ? eta + ' min' : null} distanceKm={distance}
          phone={trackingData?.reporter_phone} callLabel="Call Reporter" />}
      />
    </div>
  );
}

const RescueDashboard = ({ initialTab = 'pending' }) => {
  const { user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const { missions: activeTrackingReports, start: startGps, stop: stopGps } = useRescueGps();

  // Tab State: 'pending' | 'my_requests' | 'units'
  const [activeTab, setActiveTab] = useState(() => {
    if (location.pathname === '/my-rescue-requests' || initialTab === 'my_requests') {
      return 'my_requests';
    }
    return 'pending';
  });
  const [myRequestsFilter, setMyRequestsFilter] = useState('active'); // 'active' | 'completed' | 'all'
  const [expandedMaps, setExpandedMaps] = useState({});
  const [routeMetricsMap, setRouteMetricsMap] = useState({});
  const [wsFeedConnected, setWsFeedConnected] = useState(false);

  const [stats, setStats] = useState(null);
  const [pendingRequests, setPendingRequests] = useState([]);
  const acceptedRequestIds = useRef(new Set());
  const [pendingLoadFailed, setPendingLoadFailed] = useState(false);
  const [myRequests, setMyRequests] = useState([]);
  const [teams, setTeams] = useState([]);
  const [smsDispatches, setSmsDispatches] = useState([]);
  const [smsStatus, setSmsStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  // Status message & Alert states
  const [alertMessage, setAlertMessage] = useState(null);
  const [actionLoadingId, setActionLoadingId] = useState(null);

  // Device Geolocation state
  const [userCoords, setUserCoords] = useState(null);
  const [geoError, setGeoError] = useState(null);

  // Register / Edit Unit Modal Form
  const [showTeamModal, setShowTeamModal] = useState(false);
  const [editingTeamId, setEditingTeamId] = useState(null);
  const [teamName, setTeamName] = useState('');
  const [teamPhone, setTeamPhone] = useState('');
  const [teamAddress, setTeamAddress] = useState('');
  const [teamDistrict, setTeamDistrict] = useState('Ballari');
  const [teamTaluk, setTeamTaluk] = useState('Ballari');
  const [teamLatitude, setTeamLatitude] = useState('');
  const [teamLongitude, setTeamLongitude] = useState('');
  const [teamArea, setTeamArea] = useState('Ballari Region');
  const [teamStatus, setTeamStatus] = useState('active');
  const [submittingTeam, setSubmittingTeam] = useState(false);

  // Synchronize tab when navigating via top Navbar links
  useEffect(() => {
    if (location.pathname === '/my-rescue-requests') {
      setActiveTab('my_requests');
    } else if (location.pathname === '/rescue-dashboard') {
      setActiveTab(initialTab || 'pending');
    }
  }, [location.pathname, initialTab]);

  // Track Real Device Geolocation
  useEffect(() => {
    if (!navigator.geolocation) {
      setGeoError('Geolocation is not supported by your browser');
      return;
    }

    const handleSuccess = (pos) => {
      setUserCoords({
        latitude: pos.coords.latitude,
        longitude: pos.coords.longitude
      });
      setGeoError(null);
    };

    const handleError = (err) => {
      setGeoError(err.message || 'Unable to retrieve location');
    };

    navigator.geolocation.getCurrentPosition(handleSuccess, handleError, {
      enableHighAccuracy: true,
      timeout: 10000
    });

    const watchId = navigator.geolocation.watchPosition(handleSuccess, handleError, {
      enableHighAccuracy: true,
      maximumAge: 10000,
      timeout: 15000
    });

    return () => navigator.geolocation.clearWatch(watchId);
  }, []);

  // Fetch all rescue operational data
  const loadDashboardData = useCallback(async (isBackground = false) => {
    if (!isBackground) setRefreshing(true);
    try {
      const [statsData, pendingData, myData, teamsData, smsData, smsStatusData] = await Promise.all([
        rescueService.getDashboardStats().catch(() => null),
        rescueService.getPendingRequests({ includeUnavailable: true }).catch(() => null),
        rescueService.getMyRequests().catch(() => null),
        rescueService.getTeams().catch(() => []),
        rescueService.getSmsDispatches().catch(() => []),
        rescueService.getSmsStatus().catch(() => null)
      ]);

      if (statsData) setStats(statsData);
      setPendingLoadFailed(pendingData === null);
      if (pendingData) setPendingRequests(pendingData.filter((report) => !acceptedRequestIds.current.has(report.id)));
      setMyRequests((prev) => {
        if (!myData) return prev;
        const prevMap = new Map(prev.map((item) => [item.id, item]));
        return myData.map((item) => {
          const existing = prevMap.get(item.id);
          if (existing?.last_location_update && existing.assigned_team_id === item.assigned_team_id) {
            const existingTime = parseUtcDate(existing.last_location_update)?.getTime();
            const incomingTime = parseUtcDate(item.last_location_update)?.getTime();
            if (Number.isFinite(existingTime) && (!Number.isFinite(incomingTime) || incomingTime < existingTime)) {
              return {
                ...item,
                team_latitude: existing.team_latitude,
                team_longitude: existing.team_longitude,
                team_accuracy: existing.team_accuracy,
                location_is_demo: existing.location_is_demo,
                last_location_update: existing.last_location_update,
                distance_km: existing.distance_km,
                eta_minutes: existing.eta_minutes
              };
            }
          }
          return item;
        });
      });
      setTeams(teamsData || []);
      setSmsDispatches(smsData || []);
      if (smsStatusData) setSmsStatus(smsStatusData);
    } catch (err) {
      console.error('Failed to load rescue dashboard data:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  // Initial Load, Live WebSocket Feed & Auto-polling Fallback
  useEffect(() => {
    loadDashboardData(false);

    let ws = null;
    let reconnectTimer = null;
    let pingInterval = null;
    let isUnmounted = false;

    const connectFeed = () => {
      if (isUnmounted) return;
      try {
        ws = new WebSocket(trackingSocketUrl('/ws/rescues/feed'));

        ws.onopen = () => {
          setWsFeedConnected(true);
          if (pingInterval) clearInterval(pingInterval);
          pingInterval = setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) {
              ws.send('ping');
            }
          }, 20000);
        };

        ws.onmessage = (event) => {
          if (event.data === 'pong') return;
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === 'new_report' && msg.report) {
              loadDashboardData(true);
            } else if (msg.type === 'request_accepted') {
              acceptedRequestIds.current.add(msg.report_id);
              setPendingRequests((prev) => prev.filter((r) => r.id !== msg.report_id));
              loadDashboardData(true);
            } else if (msg.type === 'sms_update') {
              loadDashboardData(true);
            } else if (msg.type === 'location_update') {
              setMyRequests((prev) =>
                prev.map((r) => {
                  if (r.id !== msg.report_id || (msg.rescue_team_id && r.assigned_team_id !== msg.rescue_team_id)) return r;
                  if (msg.timestamp && r.last_location_update) {
                    const msgTime = parseUtcDate(msg.timestamp)?.getTime();
                    const prevTime = parseUtcDate(r.last_location_update)?.getTime();
                    if (!isNaN(msgTime) && !isNaN(prevTime) && msgTime < prevTime) {
                      return r;
                    }
                  }
                  return {
                    ...r,
                    team_latitude: msg.latitude ?? r.team_latitude,
                    team_longitude: msg.longitude ?? r.team_longitude,
                    team_accuracy: msg.accuracy === undefined ? r.team_accuracy : msg.accuracy,
                    location_is_demo: msg.is_demo ?? r.location_is_demo,
                    distance_km: msg.distance_km ?? r.distance_km,
                    eta_minutes: msg.eta_minutes ?? r.eta_minutes,
                    status: msg.status || r.status,
                    last_location_update: msg.timestamp || r.last_location_update
                  };
                })
              );
            } else if (msg.type === 'status_update') {
              setMyRequests((prev) =>
                prev.map((r) =>
                  r.id === msg.report_id ? { ...r, status: msg.status || r.status } : r
                )
              );
              if (COMPLETED_STATUSES.includes((msg.status || '').toLowerCase())) {
                stopGps(msg.report_id);
                loadDashboardData(true);
              }
            }
          } catch (e) {
            console.error('Error processing NGO feed WebSocket message:', e);
          }
        };

        ws.onclose = () => {
          setWsFeedConnected(false);
          if (pingInterval) clearInterval(pingInterval);
          if (!isUnmounted) {
            reconnectTimer = setTimeout(connectFeed, 3000);
          }
        };

        ws.onerror = () => {
          setWsFeedConnected(false);
          ws.close();
        };
      } catch (err) {
        console.error('Failed to establish NGO feed WebSocket:', err);
      }
    };

    connectFeed();

    const intervalId = setInterval(() => {
      loadDashboardData(true);
    }, 5000);

    return () => {
      isUnmounted = true;
      if (pingInterval) clearInterval(pingInterval);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
      clearInterval(intervalId);
    };
  }, [loadDashboardData, stopGps]);

  const [autoDemo, setAutoDemo] = useState(false);

  useEffect(() => {
    for (const mission of myRequests) {
      if (COMPLETED_STATUSES.includes((mission.status || '').toLowerCase().trim()) && activeTrackingReports[mission.id]?.active) {
        stopGps(mission.id);
      }
    }
  }, [myRequests, activeTrackingReports, stopGps]);

  const startLiveTracking = (reportId) => {
    startGps(reportId);
    setExpandedMaps((prev) => ({ ...prev, [reportId]: true }));
  };

  const openAcceptedMission = (reportId, scheduleDemo = autoDemo) => {
    if (!scheduleDemo) startGps(reportId);
    navigate(`/rescue-navigation/${reportId}`, {
      state: scheduleDemo ? { demoStartAt: Date.now() + 10000 } : null,
    });
  };

  // Handle Accept Rescue Request
  const handleAcceptRescue = async (reportId) => {
    setActionLoadingId(reportId);
    setAlertMessage(null);

    try {
      const acceptedReport = await rescueService.acceptRequest(reportId);
      acceptedRequestIds.current.add(reportId);
      setAlertMessage({
        type: 'success',
        text: `🚨 Rescue Request #${reportId} accepted successfully! Assigned to your rescue unit.`
      });

      setPendingRequests((prev) => prev.filter((r) => r.id !== reportId));
      setMyRequests((prev) => {
        const filtered = prev.filter((r) => r.id !== reportId);
        return [acceptedReport, ...filtered];
      });

      openAcceptedMission(acceptedReport.id);
    } catch (err) {
      console.error('Failed to accept rescue request:', err);
      const errorDetail =
        err.response?.data?.detail ||
        (err.response?.status === 409
          ? 'This rescue request is already assigned or no longer pending.'
          : err.response?.status === 403
          ? 'You must be logged in as an authorized rescue unit or administrator to accept requests.'
          : 'Failed to accept rescue request. Please try again.');
      setAlertMessage({
        type: 'danger',
        text: errorDetail
      });
      await loadDashboardData(true);
    } finally {
      setActionLoadingId(null);
    }
  };

  // Handle SMS ACCEPT / REJECT response
  const handleSmsAction = async (dispatchItem, action) => {
    setActionLoadingId(dispatchItem.id);
    setAlertMessage(null);
    try {
      const res = await rescueService.respondToSms({
        report_id: dispatchItem.report_id,
        team_id: dispatchItem.team_id,
        action
      });
      setAlertMessage({
        type: action === 'ACCEPT' ? 'success' : 'info',
        text: res.reply_message || `SMS response (${action}) processed for Case #${dispatchItem.report_id}.`
      });
      if (res.status === 'accepted') {
        openAcceptedMission(res.report_id);
      } else {
        await loadDashboardData(true);
      }
    } catch (err) {
      setAlertMessage({
        type: 'danger',
        text: err.response?.data?.detail || `Failed to process SMS ${action} reply.`
      });
      await loadDashboardData(true);
    } finally {
      setActionLoadingId(null);
    }
  };

  // Status Progression Handler
  const handleUpdateStatus = async (reportId, newStatus) => {
    setActionLoadingId(reportId);
    setAlertMessage(null);

    try {
      await rescueService.updateRescueStatus(reportId, newStatus);
      setAlertMessage({
        type: 'success',
        text: `Rescue Request #${reportId} status updated to "${newStatus.replace(/_/g, ' ').toUpperCase()}".`
      });

      if (COMPLETED_STATUSES.includes(newStatus.toLowerCase())) {
        stopGps(reportId);
      } else if (
        ['on_the_way', 'arrived', 'rescue_in_progress'].includes(newStatus.toLowerCase()) &&
        !activeTrackingReports[reportId]?.active
      ) {
        startLiveTracking(reportId);
      }

      await loadDashboardData(true);
    } catch (err) {
      setAlertMessage({
        type: 'danger',
        text: err.response?.data?.detail || 'Failed to update rescue status.'
      });
    } finally {
      setActionLoadingId(null);
    }
  };

  // Open Register Unit Modal
  const openCreateTeamModal = () => {
    setEditingTeamId(null);
    setTeamName('');
    setTeamPhone('');
    setTeamAddress('');
    setTeamDistrict('Ballari');
    setTeamTaluk('Ballari');
    setTeamLatitude('');
    setTeamLongitude('');
    setTeamArea('Ballari Region');
    setTeamStatus('active');
    setShowTeamModal(true);
  };

  // Open Edit Unit Modal
  const openEditTeamModal = (team) => {
    setEditingTeamId(team.id);
    setTeamName(team.name || '');
    setTeamPhone(team.contact_phone || '');
    setTeamAddress(team.address || '');
    setTeamDistrict(team.district || '');
    setTeamTaluk(team.taluk || '');
    setTeamLatitude(team.latitude != null ? String(team.latitude) : '');
    setTeamLongitude(team.longitude != null ? String(team.longitude) : '');
    setTeamArea(team.area_of_operation || '');
    setTeamStatus(team.status || 'active');
    setShowTeamModal(true);
  };

  // Create or Update Rescue Unit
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
      status: teamStatus || 'active'
    };

    try {
      if (editingTeamId) {
        await rescueService.updateTeam(editingTeamId, payload);
        setAlertMessage({
          type: 'success',
          text: `Rescue unit "${teamName}" updated successfully!`
        });
      } else {
        await rescueService.createTeam(payload);
        setAlertMessage({
          type: 'success',
          text: `Rescue unit "${teamName}" saved successfully!`
        });
      }
      setShowTeamModal(false);
      setEditingTeamId(null);
      await loadDashboardData(false);
    } catch (err) {
      setAlertMessage({
        type: 'danger',
        text: err.response?.data?.detail || 'Failed to save rescue unit. Please verify input.'
      });
    } finally {
      setSubmittingTeam(false);
    }
  };

  // Quick toggle status on an owned Rescue Unit
  const handleToggleTeamStatus = async (team, nextStatus) => {
    try {
      await rescueService.updateTeam(team.id, { status: nextStatus });
      setAlertMessage({
        type: 'success',
        text: `Unit "${team.name}" status set to ${nextStatus.toUpperCase()}.`
      });
      await loadDashboardData(true);
    } catch (err) {
      setAlertMessage({
        type: 'danger',
        text: err.response?.data?.detail || 'Unable to update rescue unit status.'
      });
    }
  };

  // Helper for Google Maps Navigation URL: navigates from origin (team GPS or current user) to fixed animal destination
  const getGoogleMapsDirectionsUrl = (destLat, destLng, originLat, originLng) => {
    if (destLat == null || destLng == null) return '#';
    const dest = `${destLat},${destLng}`;
    let oLat = originLat;
    let oLng = originLng;
    if (oLat == null || oLng == null) {
      oLat = userCoords?.latitude ?? null;
      oLng = userCoords?.longitude ?? null;
    }

    if (oLat != null && oLng != null) {
      const distKm = calculateExactDistanceKm(oLat, oLng, destLat, destLng);
      // Only pass explicit origin when separated by >= 20m; otherwise let Google Maps use device's live navigation origin
      if (distKm != null && distKm >= 0.02) {
        return `https://www.google.com/maps/dir/?api=1&origin=${oLat},${oLng}&destination=${dest}&travelmode=driving`;
      }
    }
    return `https://www.google.com/maps/dir/?api=1&destination=${dest}&travelmode=driving`;
  };

  if (loading) return <Loader label="Loading Rescue Operations Command..." />;

  const activeRescuesList = myRequests.filter(
    (r) => !COMPLETED_STATUSES.includes((r.status || '').toLowerCase().trim())
  );
  const completedRescuesList = myRequests.filter((r) =>
    COMPLETED_STATUSES.includes((r.status || '').toLowerCase().trim())
  );
  const filteredMyRequests =
    myRequestsFilter === 'active'
      ? activeRescuesList
      : myRequestsFilter === 'completed'
      ? completedRescuesList
      : myRequests;

  const activeUnitsCount = teams.filter(
    (t) => (t.status || 'active').toLowerCase() === 'active'
  ).length;
  const availableRequestsCount = pendingRequests.filter((report) => report.can_accept).length;

  return (
    <div className="page-container">
      {/* Top Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <h1 style={{ fontSize: '1.8rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
              <ShieldAlert color="var(--danger)" size={32} />
              Rescue Command Dashboard
            </h1>
            {refreshing && (
              <RefreshCw size={16} color="var(--primary)" style={{ animation: 'spin 1s linear infinite' }} />
            )}
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginTop: '0.2rem' }}>
            Emergency animal rescue dispatch, real-time GPS navigation, and active field operations.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          {/* GPS Location Indicator Badge */}
          <div style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.4rem',
            padding: '0.4rem 0.8rem',
            borderRadius: 'var(--radius-full)',
            fontSize: '0.8rem',
            fontWeight: 600,
            background: userCoords ? '#ecfdf5' : '#fffbeb',
            color: userCoords ? '#047857' : '#b45309',
            border: `1px solid ${userCoords ? '#d1fae5' : '#fef3c7'}`
          }}>
            <Compass size={14} />
            <span>
              {userCoords
                ? `GPS Active: ${userCoords.latitude.toFixed(4)}, ${userCoords.longitude.toFixed(4)}`
                : geoError || 'Rescue team location unavailable'}
            </span>
          </div>

          <div style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.4rem',
            padding: '0.4rem 0.75rem',
            borderRadius: 'var(--radius-full)',
            fontSize: '0.78rem',
            fontWeight: 700,
            background: wsFeedConnected ? '#ecfdf5' : '#fffbeb',
            color: wsFeedConnected ? '#047857' : '#b45309',
            border: `1px solid ${wsFeedConnected ? '#a7f3d0' : '#fde68a'}`
          }}>
            <Radio size={13} />
            <span>{wsFeedConnected ? 'Live Sync On' : 'Sync Reconnecting...'}</span>
          </div>

          {Object.values(activeTrackingReports).some((tracking) => tracking.active && tracking.updatedAt && !tracking.error) && (
            <div style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.35rem',
              padding: '0.4rem 0.75rem',
              borderRadius: 'var(--radius-full)',
              fontSize: '0.78rem',
              fontWeight: 700,
              background: '#eff6ff',
              color: '#1d4ed8',
              border: '1px solid #bfdbfe'
            }}>
              <Radio size={13} color="#2563eb" />
              <span>Broadcasting Telemetry</span>
            </div>
          )}

          <Button variant="secondary" icon={RefreshCw} onClick={() => loadDashboardData(false)}>
            Refresh
          </Button>

          <Button variant="primary" icon={PlusCircle} onClick={openCreateTeamModal}>
            Register Unit
          </Button>
          <label className="dashboard-demo-option">
            <input type="checkbox" checked={autoDemo} onChange={(event) => setAutoDemo(event.target.checked)} />
            Start demo 10 seconds after accepting
          </label>
        </div>
      </div>

      {/* Alert Banner */}
      {alertMessage && (
        <div style={{
          padding: '1rem 1.25rem',
          borderRadius: 'var(--radius-sm)',
          marginBottom: '1.5rem',
          fontWeight: 600,
          fontSize: '0.9rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          background: alertMessage.type === 'success' ? '#ecfdf5' : alertMessage.type === 'danger' ? '#fef2f2' : '#fffbeb',
          color: alertMessage.type === 'success' ? '#047857' : alertMessage.type === 'danger' ? '#b91c1c' : '#b45309',
          border: `1px solid ${alertMessage.type === 'success' ? '#a7f3d0' : alertMessage.type === 'danger' ? '#fecaca' : '#fde68a'}`
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            {alertMessage.type === 'success' ? <CheckCircle2 size={20} /> : <AlertTriangle size={20} />}
            <span>{alertMessage.text}</span>
          </div>
          <button
            type="button"
            onClick={() => setAlertMessage(null)}
            style={{ background: 'none', border: 'none', cursor: 'pointer', fontWeight: 800, fontSize: '1.1rem', color: 'inherit' }}
          >
            ×
          </button>
        </div>
      )}

      {/* Dynamic Metrics Row */}
      {stats && (
        <div className="grid-4" style={{ marginBottom: '2rem' }}>
          <div
            className="card"
            style={{ borderLeft: '4px solid var(--danger)', cursor: 'pointer' }}
            onClick={() => setActiveTab('pending')}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Available Nearby Requests
              </span>
              <AlertTriangle size={18} color="var(--danger)" />
            </div>
            <h2 style={{ fontSize: '2.2rem', fontWeight: 800, color: 'var(--danger)', marginTop: '0.2rem' }}>
              {availableRequestsCount}
            </h2>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Eligible for your unit</span>
          </div>

          <div
            className="card"
            style={{ borderLeft: '4px solid var(--warning)', cursor: 'pointer' }}
            onClick={() => { setMyRequestsFilter('active'); setActiveTab('my_requests'); }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                My Active Rescues
              </span>
              <Car size={18} color="var(--warning)" />
            </div>
            <h2 style={{ fontSize: '2.2rem', fontWeight: 800, color: 'var(--warning)', marginTop: '0.2rem' }}>
              {activeRescuesList.length}
            </h2>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Assigned to your unit</span>
          </div>

          <div
            className="card"
            style={{ borderLeft: '4px solid var(--success)', cursor: 'pointer' }}
            onClick={() => { setMyRequestsFilter('completed'); setActiveTab('my_requests'); }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Successfully Rescued
              </span>
              <CheckCircle2 size={18} color="var(--success)" />
            </div>
            <h2 style={{ fontSize: '2.2rem', fontWeight: 800, color: 'var(--success)', marginTop: '0.2rem' }}>
              {stats.rescued_count || 0}
            </h2>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Completed missions</span>
          </div>

          <div
            className="card"
            style={{ borderLeft: '4px solid var(--primary)', cursor: 'pointer' }}
            onClick={() => setActiveTab('units')}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Operational Units
              </span>
              <Users size={18} color="var(--primary)" />
            </div>
            <h2 style={{ fontSize: '2.2rem', fontWeight: 800, color: 'var(--primary)', marginTop: '0.2rem' }}>
              {activeUnitsCount}
            </h2>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              Active field teams ({teams.length} total)
            </span>
          </div>
        </div>
      )}

      {/* Navigation Tabs */}
      <div style={{ display: 'flex', flexWrap: 'wrap', position: 'relative', zIndex: 20, pointerEvents: 'auto', borderBottom: '2px solid var(--border)', marginBottom: '1.5rem', gap: '0.5rem' }}>
        <button
          type="button"
          onClick={(e) => { e.preventDefault(); e.stopPropagation(); setActiveTab('pending'); }}
          style={{
            padding: '0.75rem 1.25rem',
            background: 'none',
            border: 'none',
            borderBottom: activeTab === 'pending' ? '3px solid var(--danger)' : '3px solid transparent',
            color: activeTab === 'pending' ? 'var(--danger)' : 'var(--text-muted)',
            fontWeight: 700,
            fontSize: '1rem',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            marginBottom: '-2px'
          }}
        >
          <AlertTriangle size={18} />
          Pending Rescue Requests ({pendingRequests.length})
        </button>

        <button
          type="button"
          onClick={(e) => { e.preventDefault(); e.stopPropagation(); setActiveTab('my_requests'); }}
          style={{
            padding: '0.75rem 1.25rem',
            background: 'none',
            border: 'none',
            borderBottom: activeTab === 'my_requests' ? '3px solid var(--primary)' : '3px solid transparent',
            color: activeTab === 'my_requests' ? 'var(--primary)' : 'var(--text-muted)',
            fontWeight: 700,
            fontSize: '1rem',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            marginBottom: '-2px'
          }}
        >
          <HeartHandshake size={18} />
          My Active Rescues ({activeRescuesList.length})
        </button>

        <button
          type="button"
          onClick={(e) => { e.preventDefault(); e.stopPropagation(); setActiveTab('units'); }}
          style={{
            padding: '0.75rem 1.25rem',
            background: 'none',
            border: 'none',
            borderBottom: activeTab === 'units' ? '3px solid var(--primary)' : '3px solid transparent',
            color: activeTab === 'units' ? 'var(--primary)' : 'var(--text-muted)',
            fontWeight: 700,
            fontSize: '1rem',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            marginBottom: '-2px'
          }}
        >
          <Users size={18} />
          Rescue Units ({activeUnitsCount} active / {teams.length})
        </button>

        <button
          type="button"
          onClick={(e) => { e.preventDefault(); e.stopPropagation(); setActiveTab('sms'); }}
          style={{
            padding: '0.75rem 1.25rem',
            background: 'none',
            border: 'none',
            borderBottom: activeTab === 'sms' ? '3px solid var(--primary)' : '3px solid transparent',
            color: activeTab === 'sms' ? 'var(--primary)' : 'var(--text-muted)',
            fontWeight: 700,
            fontSize: '1rem',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            marginBottom: '-2px'
          }}
        >
          <MessageSquare size={18} />
          SMS Alerts ({smsDispatches.filter(d => d.response_status === 'pending').length} pending / {smsDispatches.length})
        </button>
      </div>

      {/* ======================================================== */}
      {/* TAB 1: PENDING RESCUE REQUESTS                           */}
      {/* ======================================================== */}
      {activeTab === 'pending' && (
        <div>
          {pendingLoadFailed && (
            <p role="alert" style={{ color: 'var(--danger)', marginBottom: '1rem' }}>
              Could not refresh pending reports. Use Refresh to try again.
            </p>
          )}
          {pendingRequests.length === 0 ? (
            !pendingLoadFailed && <div className="card" style={{ textAlign: 'center', padding: '3.5rem 1.5rem' }}>
              <CheckCircle2 size={48} color="var(--success)" style={{ margin: '0 auto 1rem' }} />
              <h3 style={{ fontSize: '1.3rem', fontWeight: 700, marginBottom: '0.5rem' }}>
                No Pending Rescue Requests
              </h3>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(360px, 1fr))', gap: '1.5rem' }}>
              {pendingRequests.map((report) => {
                const distance = report.distance_km != null ? report.distance_km : null;
                const eta = report.eta_minutes != null ? report.eta_minutes : calculateEta(distance);
                const relativeTime = formatRelativeTime(report.created_at);
                const sev = (report.severity || 'medium').toLowerCase();
                const hasCoords = report.latitude != null && report.longitude != null;

                return (
                  <div
                    key={report.id}
                    className="card"
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'space-between',
                      borderTop: `4px solid ${
                        sev === 'critical'
                          ? 'var(--danger)'
                          : sev === 'high'
                          ? '#f97316'
                          : 'var(--warning)'
                      }`
                    }}
                  >
                    <div>
                      {/* Card Header */}
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                        <span className={`role-pill severity-${sev}`}>
                          {sev.toUpperCase()} URGENCY
                        </span>
                        <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                          <Clock size={13} />
                          {relativeTime}
                        </span>
                      </div>

                      {/* Photo or Fallback */}
                      {report.photo_url ? (
                        <div style={{ width: '100%', height: 180, borderRadius: 'var(--radius-sm)', overflow: 'hidden', marginBottom: '1rem', backgroundColor: '#f1f5f9' }}>
                          <img
                            src={report.photo_url}
                            alt={report.title}
                            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                            onError={(e) => { e.target.style.display = 'none'; }}
                          />
                        </div>
                      ) : (
                        <div style={{ width: '100%', height: 120, borderRadius: 'var(--radius-sm)', backgroundColor: '#f8fafc', border: '1px dashed var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: '1rem', color: 'var(--text-muted)', fontSize: '0.85rem', gap: '0.5rem' }}>
                          <AlertTriangle size={24} color="var(--warning)" />
                          <span>No Image Uploaded</span>
                        </div>
                      )}

                      {/* Title & Species */}
                      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.5rem', marginBottom: '0.4rem' }}>
                        <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-main)', lineHeight: 1.3 }}>
                          #{report.id} {report.title}
                        </h3>
                        <span style={{ background: '#f1f5f9', padding: '0.2rem 0.6rem', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem', fontWeight: 700, whiteSpace: 'nowrap' }}>
                          {report.animal_type}
                        </span>
                      </div>

                      {/* AI Injury Detection Pill */}
                      {report.is_injured_ai && (
                        <div style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.35rem',
                          background: report.is_injured_ai.toLowerCase() === 'yes' ? '#fef2f2' : 'var(--bg-main)',
                          color: report.is_injured_ai.toLowerCase() === 'yes' ? '#b91c1c' : 'var(--text-muted)',
                          border: `1px solid ${report.is_injured_ai.toLowerCase() === 'yes' ? '#fecaca' : 'var(--border)'}`,
                          padding: '0.2rem 0.55rem',
                          borderRadius: 'var(--radius-full)',
                          fontSize: '0.75rem',
                          fontWeight: 700,
                          marginBottom: '0.75rem'
                        }}>
                          <Sparkles size={12} />
                          <span>{{
                            yes: 'Possible injury detected',
                            no: 'No visible injury detected',
                            unknown: 'Injury assessment unavailable'
                          }[report.is_injured_ai.toLowerCase()] || 'Injury assessment unavailable'}</span>
                        </div>
                      )}

                      {/* Description */}
                      <p style={{
                        fontSize: '0.875rem',
                        color: 'var(--text-main)',
                        marginBottom: '1rem',
                        lineHeight: 1.5,
                        display: '-webkit-box',
                        WebkitLineClamp: 3,
                        WebkitBoxOrient: 'vertical',
                        overflow: 'hidden'
                      }}>
                        {report.description}
                      </p>

                      {/* Location, Distance & Dynamic ETA */}
                      <div style={{ background: '#f8fafc', padding: '0.75rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', marginBottom: '1.25rem', fontSize: '0.825rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: 'var(--text-main)' }}>
                          <MapPin size={14} color="var(--primary)" />
                          <span style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {report.address || (hasCoords ? `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}` : 'Location pending')}
                          </span>
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                          <span>
                            GPS: {hasCoords ? `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}` : 'N/A'}
                          </span>
                          {distance !== null && (
                            <span style={{ fontWeight: 700, color: 'var(--primary)' }}>
                              📍 {distance} km (~{eta ?? '?'} min ETA)
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Actions */}
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.4fr', gap: '0.75rem' }}>
                      <Link
                        to={`/reports/${report.id}`}
                        className="btn btn-secondary"
                        style={{ padding: '0.55rem', fontSize: '0.85rem' }}
                      >
                        View Details
                      </Link>

                      {report.can_accept ? (
                        <Button
                          variant="danger"
                          loading={actionLoadingId === report.id}
                          disabled={actionLoadingId === report.id}
                          onClick={() => handleAcceptRescue(report.id)}
                          style={{ padding: '0.55rem', fontSize: '0.85rem' }}
                        >
                          🚨 ACCEPT RESCUE REQUEST
                        </Button>
                      ) : (
                        <span style={{ alignSelf: 'center', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                          Unavailable to your unit
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ======================================================== */}
      {/* TAB 2: MY ACTIVE RESCUE REQUESTS                         */}
      {/* ======================================================== */}
      {activeTab === 'my_requests' && (
        <div>
          {/* Filter Pills */}
          {myRequests.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1.25rem', flexWrap: 'wrap' }}>
              {[
                { key: 'active', label: `Active Missions (${activeRescuesList.length})` },
                { key: 'completed', label: `Completed (${completedRescuesList.length})` },
                { key: 'all', label: `All Assigned (${myRequests.length})` }
              ].map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setMyRequestsFilter(opt.key)}
                  className={`btn ${myRequestsFilter === opt.key ? 'btn-primary' : 'btn-secondary'}`}
                  style={{ padding: '0.4rem 0.9rem', fontSize: '0.85rem' }}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          )}

          {myRequests.length === 0 ? (
            <div className="card" style={{ textAlign: 'center', padding: '3.5rem 1.5rem' }}>
              <HeartHandshake size={48} color="var(--primary)" style={{ margin: '0 auto 1rem' }} />
              <h3 style={{ fontSize: '1.3rem', fontWeight: 700, marginBottom: '0.5rem' }}>
                No Rescues Currently Assigned
              </h3>
              <p style={{ color: 'var(--text-muted)', maxWidth: 450, margin: '0 auto 1.5rem' }}>
                Your unit has no active rescue operations. Check the pending emergencies list to accept and respond to emergency reports.
              </p>
              <Button variant="primary" onClick={() => setActiveTab('pending')}>
                View Pending Emergencies
              </Button>
            </div>
          ) : filteredMyRequests.length === 0 ? (
            <div className="card" style={{ textAlign: 'center', padding: '2.5rem 1.5rem' }}>
              <p style={{ color: 'var(--text-muted)', marginBottom: '1rem' }}>
                No missions in "{myRequestsFilter}" filter.
              </p>
              <Button variant="secondary" onClick={() => setMyRequestsFilter('all')}>
                Show All Assigned ({myRequests.length})
              </Button>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
              {filteredMyRequests.map((report, index) => {
                const statusObj = getReportStatus(report.status);
                const gps = activeTrackingReports[report.id];
                const savedGpsTime = parseUtcDate(report.last_location_update);
                const localFixIsLatest = gps?.updatedAt && (!savedGpsTime || gps.updatedAt >= savedGpsTime);
                const effVehicleLat = (localFixIsLatest ? gps.lat : report.team_latitude) ?? report.assigned_team?.latitude;
                const effVehicleLng = (localFixIsLatest ? gps.lng : report.team_longitude) ?? report.assigned_team?.longitude;
                const effAccuracy = localFixIsLatest ? gps.accuracy : report.team_accuracy;
                const hasAnimalCoords = report.latitude != null && report.longitude != null;
                const roadMetrics = routeMetricsMap[report.id];
                const approxDistance = hasAnimalCoords
                  ? calculateDistanceKm(effVehicleLat, effVehicleLng, report.latitude, report.longitude)
                  : null;
                const distance = roadMetrics?.distanceKm != null ? roadMetrics.distanceKm : approxDistance;
                const eta = roadMetrics?.etaMinutes != null
                  ? roadMetrics.etaMinutes
                  : distance != null
                  ? calculateEta(distance)
                  : report.eta_minutes;

                const directionsUrl = getGoogleMapsDirectionsUrl(
                  report.latitude,
                  report.longitude,
                  effVehicleLat,
                  effVehicleLng
                );

                const currentStatus = (report.status || 'accepted').toLowerCase().trim();
                const currentStepOrder = STATUS_STEP_ORDER[currentStatus] ?? 1;
                const isCompleted = COMPLETED_STATUSES.includes(currentStatus);
                const sev = (report.severity || 'medium').toLowerCase();
                const isMapExpanded =
                  expandedMaps[report.id] ?? (Boolean(activeTrackingReports[report.id]?.active) || (!isCompleted && index === 0));
                const parsedLastGps = localFixIsLatest ? gps.updatedAt : savedGpsTime;
                const lastGpsText = parsedLastGps
                  ? `${formatRelativeTime(parsedLastGps)} (${parsedLastGps.toLocaleTimeString()})`
                  : 'No GPS fix yet';
                const gpsStatus = report.location_is_demo && !localFixIsLatest ? 'Simulated vehicle position'
                  : !parsedLastGps
                  ? 'Waiting for vehicle GPS'
                  : Date.now() - parsedLastGps.getTime() < 35000
                    ? 'Receiving vehicle GPS'
                    : 'Showing last known vehicle location';

                return (
                  <div
                    key={report.id}
                    className="card"
                    style={{
                      borderLeft: isCompleted ? '5px solid var(--success)' : '5px solid var(--primary)',
                      padding: '1.5rem'
                    }}
                  >
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr auto', gap: '1.5rem', alignItems: 'flex-start' }}>
                      <div>
                        {/* Status + Urgency Bar */}
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.6rem', flexWrap: 'wrap' }}>
                          <span className={`status-pill ${statusObj.badgeClass}`} style={{ fontSize: '0.8rem', padding: '0.3rem 0.75rem' }}>
                            {statusObj.label}
                          </span>
                          <span className={`role-pill severity-${sev}`}>
                            {sev.toUpperCase()} PRIORITY
                          </span>
                          <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                            Reported {formatRelativeTime(report.created_at)}
                          </span>
                        </div>

                        <h2 style={{ fontSize: '1.35rem', fontWeight: 800, marginBottom: '0.5rem', color: 'var(--text-main)' }}>
                          #{report.id} {report.title} ({report.animal_type})
                        </h2>
                        {report.assigned_team?.name && <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Assigned unit {report.assigned_team.name}</p>}

                        {gps?.error && <p role="alert" style={{ color: "var(--danger)", marginBottom: ".75rem" }}>{gps.error}</p>}
                        {gps?.active && !gps.error && (
                          <div style={{
                            background: '#ecfdf5',
                            border: '1.5px solid #10b981',
                            borderRadius: 'var(--radius-sm)',
                            padding: '0.6rem 0.9rem',
                            marginBottom: '1rem',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            flexWrap: 'wrap',
                            gap: '0.5rem'
                          }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#047857', fontWeight: 800, fontSize: '0.85rem', flexWrap: 'wrap' }}>
                              <span style={{ width: 10, height: 10, borderRadius: '50%', background: '#10b981', display: 'inline-block', boxShadow: '0 0 0 3px rgba(16, 185, 129, 0.35)' }} />
                              <span>{gps.updatedAt ? 'GPS SHARING ACTIVE' : 'WAITING FOR FIRST GPS FIX'}</span>
                              {gps.lat != null && gps.lng != null && (
                                <span style={{ fontWeight: 600, color: '#065f46', fontSize: '0.8rem' }}>
                                  Vehicle: {gps.lat.toFixed(5)}, {gps.lng.toFixed(5)}
                                </span>
                              )}
                            </div>
                            <span style={{ fontSize: '0.8rem', color: '#047857', fontWeight: 700 }}>
                              Last updated: {lastGpsText}
                            </span>
                          </div>
                        )}

                        <p style={{ color: 'var(--text-main)', fontSize: '0.925rem', marginBottom: '1rem', lineHeight: 1.5 }}>
                          {report.description}
                        </p>

                        {/* Location Details & Direct Contact */}
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem', background: '#f8fafc', padding: '0.85rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', marginBottom: '1.25rem' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                            <MapPin size={16} color="var(--primary)" />
                            <div>
                              <div style={{ fontWeight: 600 }}>{report.address || 'Address on file'}</div>
                              <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                                GPS: {hasAnimalCoords ? `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}` : 'N/A'}
                              </div>
                            </div>
                          </div>

                          {report.reporter && (
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                              <Phone size={16} color="var(--success)" />
                              <div>
                                <div style={{ fontWeight: 600 }}>Reporter: {report.reporter.full_name}</div>
                                <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>{report.reporter.phone || report.reporter.email}</div>
                              </div>
                            </div>
                          )}

                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                            <Navigation size={16} color="var(--warning)" />
                            <div>
                              <div style={{ fontWeight: 600 }}>Distance & ETA</div>
                              <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                                {distance !== null ? `${distance} km (~${eta ?? '?'} min ETA)` : 'Distance calculating...'}
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>

                      {/* Photo Thumbnail if available */}
                      {report.photo_url && (
                        <div style={{ width: 140, height: 140, borderRadius: 'var(--radius-sm)', overflow: 'hidden', flexShrink: 0 }}>
                          <img
                            src={report.photo_url}
                            alt={report.title}
                            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                          />
                        </div>
                      )}
                    </div>

                    {/* Live Mission Tracking Map for Active Rescues (Toggleable to keep multi-mission view fast) */}
                    {!isCompleted && hasAnimalCoords && (
                      <div style={{ marginBottom: '1.25rem', borderRadius: 'var(--radius-sm)', overflow: 'hidden' }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                          <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-main)', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                            <Navigation size={15} color="var(--primary)" />
                            <span>Live Mission Map · {gpsStatus}</span>
                          </span>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                              {distance != null ? `📍 Distance: ${distance} km (~${eta ?? '?'} min ETA)` : 'Location pending'}
                            </span>
                            <button
                              type="button"
                              className="btn btn-secondary"
                              onClick={() => setExpandedMaps((prev) => ({ ...prev, [report.id]: !isMapExpanded }))}
                              style={{ padding: '0.25rem 0.65rem', fontSize: '0.75rem' }}
                            >
                              {isMapExpanded ? 'Hide Map' : 'Show Live Map'}
                            </button>
                          </div>
                        </div>
                        {isMapExpanded && (
                          <DashboardMissionMap
                            reportId={report.id}
                            status={report.status}
                            distance={distance}
                            eta={eta}
                            animalLat={report.latitude}
                            animalLng={report.longitude}
                            animalTitle={report.title}
                            address={report.address}
                            vehicleLat={effVehicleLat}
                            vehicleLng={effVehicleLng}
                            vehicleAccuracy={effAccuracy}
                            isDemo={report.location_is_demo && !localFixIsLatest}
                            teamName={report.assigned_team?.name || user?.full_name || 'Rescue Unit'}
                            onRouteUpdate={(metrics) => {
                              setRouteMetricsMap((prev) => {
                                const curr = prev[report.id];
                                if (
                                  curr &&
                                  curr.distanceKm === metrics.distanceKm &&
                                  curr.etaMinutes === metrics.etaMinutes &&
                                  curr.isRoadRoute === metrics.isRoadRoute
                                ) {
                                  return prev;
                                }
                                return { ...prev, [report.id]: metrics };
                              });
                            }}
                          />
                        )}
                      </div>
                    )}

                    <div style={{ marginBottom: '1rem', display: 'flex', justifyContent: 'flex-end' }}>
                      <Link
                        to={`/reports/${report.id}`}
                        className="btn btn-primary"
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.5rem',
                          textDecoration: 'none',
                          fontWeight: 700
                        }}
                      >
                        <ExternalLink size={16} />
                        VIEW FULL RESCUE DETAILS
                      </Link>
                    </div>

                    {/* Operational Actions & Status Workflow Pipeline */}
                    <div style={{ borderTop: '1px solid var(--border)', paddingTop: '1rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
                      {/* Left: Mobile GPS Tracking Button, Navigation & Live Tracking Link */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                        {!isCompleted && (
                          activeTrackingReports[report.id]?.active ? (
                            <button
                              type="button"
                              className="btn btn-danger"
                              onClick={() => stopGps(report.id)}
                              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem', fontWeight: 700 }}
                            >
                              <span>⏹️ STOP LIVE TRACKING</span>
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="btn btn-success"
                              onClick={() => startLiveTracking(report.id)}
                              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem', fontWeight: 700, background: '#059669', color: 'white' }}
                            >
                              <Radio size={15} />
                              <span>📡 START LIVE TRACKING</span>
                            </button>
                          )
                        )}

                        {!isCompleted && hasAnimalCoords && (
                          <Button variant="secondary" onClick={() => openAcceptedMission(report.id, true)}>
                            Demo Route in 10s
                          </Button>
                        )}

                        <a
                          href={directionsUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn-primary"
                          style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem' }}
                        >
                          <Navigation size={15} />
                          <span>START NAVIGATION</span>
                          <ExternalLink size={13} />
                        </a>

                        <Link
                          to={`/rescue-navigation/${report.id}`}
                          className="btn btn-secondary"
                          style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem' }}
                        >
                          <span>Open Rescue Navigation</span>
                        </Link>
                      </div>

                      {/* Right: Step-by-Step Forward-Only Status Transitions */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                        <span style={{ fontSize: '0.825rem', fontWeight: 700, color: 'var(--text-muted)', marginRight: '0.2rem' }}>
                          Status:
                        </span>

                        <button
                          type="button"
                          className={`btn ${currentStepOrder === 2 ? 'btn-primary' : 'btn-secondary'}`}
                          style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
                          disabled={actionLoadingId === report.id || currentStepOrder >= 2}
                          onClick={() => handleUpdateStatus(report.id, 'on_the_way')}
                        >
                          🚗 START RESCUE / ON THE WAY
                        </button>

                        <button
                          type="button"
                          className={`btn ${currentStepOrder === 3 ? 'btn-primary' : 'btn-secondary'}`}
                          style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
                          disabled={actionLoadingId === report.id || currentStepOrder >= 3}
                          onClick={() => handleUpdateStatus(report.id, 'arrived')}
                        >
                          📍 ARRIVED AT LOCATION
                        </button>

                        <button
                          type="button"
                          className={`btn ${currentStepOrder === 4 ? 'btn-primary' : 'btn-secondary'}`}
                          style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
                          disabled={actionLoadingId === report.id || currentStepOrder >= 4}
                          onClick={() => handleUpdateStatus(report.id, 'rescue_in_progress')}
                        >
                          🚑 START ASSISTANCE
                        </button>

                        <button
                          type="button"
                          className={`btn ${currentStepOrder === 5 ? 'btn-success' : 'btn-secondary'}`}
                          style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
                          disabled={actionLoadingId === report.id || currentStepOrder >= 5}
                          onClick={() => handleUpdateStatus(report.id, 'rescued')}
                        >
                          🐾 MARK AS RESCUED
                        </button>

                        <button
                          type="button"
                          className={`btn ${currentStepOrder >= 6 ? 'btn-success' : 'btn-secondary'}`}
                          style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
                          disabled={actionLoadingId === report.id || currentStepOrder >= 6}
                          onClick={() => handleUpdateStatus(report.id, 'completed')}
                        >
                          ✅ COMPLETE RESCUE
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ======================================================== */}
      {/* TAB 3: OPERATIONAL RESCUE UNITS                          */}
      {/* ======================================================== */}
      {activeTab === 'units' && (
        <div>
          {teams.length === 0 ? (
            <div className="card" style={{ textAlign: 'center', padding: '3.5rem 1.5rem' }}>
              <Users size={48} color="var(--primary)" style={{ margin: '0 auto 1rem' }} />
              <h3 style={{ fontSize: '1.3rem', fontWeight: 700, marginBottom: '0.5rem' }}>
                No Rescue Units Registered Yet
              </h3>
              <p style={{ color: 'var(--text-muted)', maxWidth: 450, margin: '0 auto 1.5rem' }}>
                Register your field rescue unit with GPS coordinates so nearby emergencies can be dispatched quickly.
              </p>
              <Button variant="primary" icon={PlusCircle} onClick={openCreateTeamModal}>
                Register First Unit
              </Button>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '1.25rem' }}>
              {teams.map((team) => {
                const statusStr = (team.status || 'active').toLowerCase();
                const isOwnTeam = user && (user.role === 'admin' || team.leader_id === user.id);

                return (
                  <div
                    key={team.id}
                    className="card"
                    style={{
                      padding: '1.25rem',
                      borderTop: isOwnTeam ? '4px solid var(--primary)' : '1px solid var(--border)',
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'space-between',
                      gap: '0.75rem'
                    }}
                  >
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', marginBottom: '0.5rem' }}>
                        <h3 style={{ fontSize: '1.1rem', fontWeight: 700, margin: 0 }}>{team.name}</h3>
                        <span className={`status-pill ${statusStr === 'active' ? 'status-rescued' : statusStr === 'busy' ? 'status-in_progress' : 'status-closed'}`}>
                          {statusStr.toUpperCase()}
                        </span>
                      </div>

                      {team.leader_id === user?.id && (
                        <span style={{
                          display: 'inline-block',
                          fontSize: '0.7rem',
                          fontWeight: 700,
                          color: '#1d4ed8',
                          background: '#eff6ff',
                          border: '1px solid #bfdbfe',
                          borderRadius: 'var(--radius-full)',
                          padding: '0.12rem 0.5rem',
                          marginBottom: '0.5rem'
                        }}>
                          Your Assigned Unit
                        </span>
                      )}

                      <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                        Operational Sector: <strong>{team.area_of_operation || 'General Region'}</strong>
                      </p>

                      {team.address && (
                        <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                          <MapPin size={13} color="var(--primary)" />
                          <span>{team.address}</span>
                        </p>
                      )}

                      {(team.district || team.taluk) && (
                        <p style={{ fontSize: '0.78rem', color: '#475569', marginBottom: '0.4rem' }}>
                          📍 {team.taluk ? `${team.taluk}, ` : ''}{team.district || ''}
                        </p>
                      )}

                      {team.latitude != null && team.longitude != null && (
                        <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                          Base GPS: {team.latitude.toFixed(4)}, {team.longitude.toFixed(4)}
                        </p>
                      )}

                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-main)' }}>
                        <Phone size={15} color="var(--success)" />
                        <span>{team.contact_phone}</span>
                      </div>
                    </div>

                    {isOwnTeam && (
                      <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem', display: 'flex', gap: '0.4rem', flexWrap: 'wrap', alignItems: 'center' }}>
                        <button
                          type="button"
                          onClick={() => openEditTeamModal(team)}
                          className="btn btn-secondary"
                          style={{ padding: '0.3rem 0.65rem', fontSize: '0.75rem' }}
                        >
                          <Edit2 size={12} />
                          <span>Edit</span>
                        </button>

                        {['active', 'busy', 'offline'].map((st) => (
                          <button
                            key={st}
                            type="button"
                            disabled={statusStr === st}
                            onClick={() => handleToggleTeamStatus(team, st)}
                            className={`btn ${statusStr === st ? 'btn-primary' : 'btn-secondary'}`}
                            style={{ padding: '0.3rem 0.55rem', fontSize: '0.72rem', textTransform: 'capitalize' }}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ======================================================== */}
      {/* TAB 4: SMS EMERGENCY DISPATCHES & REPLIES                */}
      {/* ======================================================== */}
      {activeTab === 'sms' && (
        <div>
          {smsStatus && (
            <div
              className="card"
              style={{
                marginBottom: '1rem',
                padding: '0.95rem 1.15rem',
                borderLeft: smsStatus.sms_configured ? '5px solid var(--success)' : '5px solid #f59e0b',
                background: smsStatus.sms_configured ? '#ecfdf5' : '#fffbeb'
              }}
            >
              {smsStatus.sms_configured ? (
                <div style={{ fontSize: '0.88rem', color: '#065f46', fontWeight: 600 }}>
                  ✅ Live Carrier SMS Gateway Active ({smsStatus.provider}). Real SMS notifications are sent to the 2 nearest active rescue units' registered mobile numbers.
                </div>
              ) : (
                <div style={{ fontSize: '0.86rem', color: '#92400e', lineHeight: 1.5 }}>
                  <strong>⚠️ Carrier SMS Gateway Not Configured (Simulation / Dashboard Mode):</strong> To send real cellular SMS messages to mobile phones, add <code>TWILIO_ACCOUNT_SID</code>, <code>TWILIO_AUTH_TOKEN</code>, and <code>TWILIO_FROM_NUMBER</code> to <code>backend/.env</code> and restart the backend. Nearest-2 matching, full SMS payloads, and <strong>ACCEPT / REJECT</strong> workflow still work live right here below.
                </div>
              )}
            </div>
          )}

          {smsDispatches.length === 0 ? (
            <div className="card" style={{ textAlign: 'center', padding: '3.5rem 1.5rem' }}>
              <MessageSquare size={48} color="var(--primary)" style={{ margin: '0 auto 1rem' }} />
              <h3 style={{ fontSize: '1.3rem', fontWeight: 700, marginBottom: '0.5rem' }}>
                No SMS Dispatches Recorded Yet
              </h3>
              <p style={{ color: 'var(--text-muted)', maxWidth: 480, margin: '0 auto' }}>
                Whenever a citizen submits a distress report, SMS alerts are automatically sent to the 2 nearest active rescue units with registered mobile numbers.
              </p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {smsDispatches.map((sms) => {
                const isPendingSms = sms.response_status === 'pending';
                const parsedSmsTime = parseUtcDate(sms.created_at);
                return (
                  <div
                    key={sms.id}
                    className="card"
                    style={{
                      padding: '1.25rem',
                      borderLeft:
                        sms.response_status === 'accepted'
                          ? '5px solid var(--success)'
                          : sms.response_status === 'rejected'
                          ? '5px solid var(--danger)'
                          : sms.response_status === 'expired'
                          ? '5px solid #94a3b8'
                          : '5px solid var(--primary)'
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <span style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--text-main)' }}>
                          {sms.rescue_request_code} — {sms.team_name || `Team #${sms.team_id}`}
                        </span>
                        <span className="status-pill status-assigned" style={{ fontSize: '0.72rem' }}>
                          Rank #{sms.rank_order} Nearest {sms.distance_km != null ? `(${sms.distance_km} km)` : ''}
                        </span>
                        <span
                          className={`status-pill ${
                            sms.response_status === 'accepted'
                              ? 'status-rescued'
                              : sms.response_status === 'rejected'
                              ? 'status-pending'
                              : 'status-closed'
                          }`}
                          style={{ fontSize: '0.72rem' }}
                        >
                          Reply: {sms.response_status.toUpperCase()}
                        </span>
                      </div>
                      <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                        To: <strong>{sms.phone_number}</strong> • Delivery: {sms.delivery_status} •{' '}
                        {parsedSmsTime ? parsedSmsTime.toLocaleString() : formatRelativeTime(sms.created_at)}
                      </span>
                    </div>

                    <pre
                      style={{
                        whiteSpace: 'pre-wrap',
                        fontFamily: 'inherit',
                        fontSize: '0.85rem',
                        background: '#f8fafc',
                        border: '1px solid var(--border)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '0.85rem',
                        marginBottom: '0.85rem',
                        color: 'var(--text-main)',
                        lineHeight: 1.5
                      }}
                    >
                      {sms.message_body}
                    </pre>

                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <Link to={`/reports/${sms.report_id}`} className="btn btn-secondary" style={{ padding: '0.4rem 0.85rem', fontSize: '0.82rem' }}>
                        View Incident #{sms.report_id}
                      </Link>

                      {isPendingSms && (
                        <div style={{ display: 'flex', gap: '0.5rem' }}>
                          <Button
                            variant="danger"
                            loading={actionLoadingId === sms.id}
                            disabled={actionLoadingId === sms.id}
                            onClick={() => handleSmsAction(sms, 'REJECT')}
                            style={{ padding: '0.4rem 0.9rem', fontSize: '0.82rem' }}
                          >
                            ❌ REJECT (Pass to Next Unit)
                          </Button>
                          <Button
                            variant="success"
                            loading={actionLoadingId === sms.id}
                            disabled={actionLoadingId === sms.id}
                            onClick={() => handleSmsAction(sms, 'ACCEPT')}
                            style={{ padding: '0.4rem 0.9rem', fontSize: '0.82rem' }}
                          >
                            ✅ ACCEPT RESCUE
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ======================================================== */}
      {/* REGISTER / EDIT UNIT MODAL                               */}
      {/* ======================================================== */}
      {showTeamModal && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(0,0,0,0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1100,
          padding: '1rem'
        }}>
          <div className="card" style={{ width: '100%', maxWidth: 520, padding: '1.75rem', maxHeight: '90vh', overflowY: 'auto' }}>
            <h2 style={{ fontSize: '1.3rem', fontWeight: 800, marginBottom: '0.35rem' }}>
              {editingTeamId ? 'Edit Operational Rescue Unit' : 'Register Operational Rescue Unit'}
            </h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
              Configure emergency response unit details, operational status, and base GPS coordinates.
            </p>

            <form onSubmit={handleSaveTeam}>
              <div className="form-group">
                <label className="form-label">Unit / Team Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g., Siruguppa Wildlife & Animal Care"
                  className="form-input"
                  value={teamName}
                  onChange={(e) => setTeamName(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Emergency Mobile Number (SMS Alerts) *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g., +91 9845012345"
                  className="form-input"
                  value={teamPhone}
                  onChange={(e) => setTeamPhone(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Physical Address / Headquarters</label>
                <input
                  type="text"
                  placeholder="e.g., Main Bazaar Road, Siruguppa"
                  className="form-input"
                  value={teamAddress}
                  onChange={(e) => setTeamAddress(e.target.value)}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">District</label>
                  <input
                    type="text"
                    placeholder="e.g., Ballari"
                    className="form-input"
                    value={teamDistrict}
                    onChange={(e) => setTeamDistrict(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Taluk / City</label>
                  <input
                    type="text"
                    placeholder="e.g., Siruguppa"
                    className="form-input"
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
                    placeholder="e.g., 15.6300"
                    className="form-input"
                    value={teamLatitude}
                    onChange={(e) => setTeamLatitude(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Base Longitude (GPS)</label>
                  <input
                    type="number"
                    step="any"
                    placeholder="e.g., 76.8900"
                    className="form-input"
                    value={teamLongitude}
                    onChange={(e) => setTeamLongitude(e.target.value)}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">Sector / Area of Operation</label>
                  <input
                    type="text"
                    placeholder="e.g., Siruguppa Taluk & Rural Outskirts"
                    className="form-input"
                    value={teamArea}
                    onChange={(e) => setTeamArea(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Unit Status</label>
                  <select
                    className="form-select"
                    value={teamStatus}
                    onChange={(e) => setTeamStatus(e.target.value)}
                  >
                    <option value="active">Active</option>
                    <option value="busy">Busy</option>
                    <option value="offline">Offline</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '1rem', marginTop: '1.5rem', justifyContent: 'flex-end' }}>
                <Button variant="secondary" type="button" onClick={() => { setShowTeamModal(false); setEditingTeamId(null); }}>
                  Cancel
                </Button>
                <Button variant="primary" type="submit" disabled={submittingTeam}>
                  {submittingTeam ? 'Saving...' : editingTeamId ? 'Save Changes' : 'Save Unit'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default RescueDashboard;
