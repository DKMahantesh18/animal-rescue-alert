import { useState, useEffect, useCallback, useRef } from 'react';
import { rescueService } from '../services/rescueService';
import { trackingSocketUrl } from '../services/api';
import { parseUtcDate } from '../utils/constants';

export function useRescueTracking(reportId) {
  const id = String(reportId);
  const [trackingData, setTrackingData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [isOnline, setIsOnline] = useState(typeof navigator !== 'undefined' ? navigator.onLine : true);
  const latestId = useRef(id);
  const fetchVersion = useRef(0);
  latestId.current = id;

  const fetchTracking = useCallback(async (isBackground = false) => {
    const version = ++fetchVersion.current;
    if (!isBackground) setRefreshing(true);
    try {
      const data = await rescueService.getRescueTracking(id);
      if (latestId.current !== id || version !== fetchVersion.current) return;
      setTrackingData((prev) => {
        if (!prev || prev.report_id !== data.report_id || prev.team_id !== data.team_id) return data;
        if (prev.route?.id === data.route?.id) data.route = prev.route;
        if (prev.last_location_update) {
          const prevTime = parseUtcDate(prev.last_location_update)?.getTime();
          const dataTime = parseUtcDate(data.last_location_update)?.getTime();
          if (prevTime && (!dataTime || dataTime < prevTime)) {
            return {
              ...data,
              team_latitude: prev.team_latitude,
              team_longitude: prev.team_longitude,
              team_accuracy: prev.team_accuracy,
              location_is_demo: prev.location_is_demo,
              last_location_update: prev.last_location_update,
              distance_km: prev.distance_km,
              eta_minutes: prev.eta_minutes
            };
          }
        }
        return data;
      });
      setError('');
    } catch (err) {
      if (!isBackground && latestId.current === id && version === fetchVersion.current) {
        setError(err.response?.data?.detail || 'Unable to load live rescue tracking.');
      }
    } finally {
      if (latestId.current === id && version === fetchVersion.current) {
        setLoading(false);
        setRefreshing(false);
      }
    }
  }, [id]);

  // Network online/offline listeners to automatically recover after connectivity drop
  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true);
      fetchTracking(true);
    };
    const handleOffline = () => {
      setIsOnline(false);
      setWsConnected(false);
    };
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, [fetchTracking]);

  useEffect(() => {
    setTrackingData(null);
    setLoading(true);
    setWsConnected(false);

    let reconnectTimeout = null;
    let pingInterval = null;
    let socket = null;
    let isUnmounted = false;

    const connectWebSocket = () => {
      if (isUnmounted) return;
      try {
        const wsUrl = trackingSocketUrl('/ws/rescues/' + id);
        const ws = new WebSocket(wsUrl);
        socket = ws;

        ws.onopen = () => {
          if (isUnmounted) return;
          setWsConnected(true);
          fetchTracking(true);
          if (pingInterval) clearInterval(pingInterval);
          pingInterval = setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send('ping');
            }
          }, 20000);
        };

        ws.onmessage = (event) => {
          if (isUnmounted || event.data === 'pong') return;
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === 'location_update') {
              if (msg.report_id && String(msg.report_id) !== String(id)) return;

              setTrackingData((prev) => {
                if (!prev || String(prev.report_id) !== String(id)) return prev;

                if (prev.last_location_update && (!msg.rescue_team_id || msg.rescue_team_id === prev.team_id)) {
                  const msgTime = parseUtcDate(msg.timestamp)?.getTime();
                  const prevTime = parseUtcDate(prev.last_location_update)?.getTime();
                  if (prevTime && (!msgTime || msgTime < prevTime)) {
                    return prev;
                  }
                }

                return {
                  ...prev,
                  team_id: msg.rescue_team_id || prev.team_id,
                  team_latitude: msg.latitude ?? prev.team_latitude,
                  team_longitude: msg.longitude ?? prev.team_longitude,
                  team_accuracy: msg.accuracy === undefined ? prev.team_accuracy : msg.accuracy,
                  location_is_demo: msg.is_demo ?? prev.location_is_demo,
                  team_name: msg.rescue_team_name || prev.team_name,
                  team_phone: msg.rescue_team_phone || prev.team_phone,
                  distance_km: msg.distance_km ?? prev.distance_km,
                  eta_minutes: msg.eta_minutes ?? prev.eta_minutes,
                  status: msg.status || prev.status,
                  last_location_update: msg.timestamp || prev.last_location_update
                };
              });
            } else if (msg.type === 'route_update') {
              fetchTracking(true);
            } else if (msg.type === 'status_update') {
              if (msg.report_id && String(msg.report_id) !== String(id)) return;
              setTrackingData((prev) => {
                if (!prev || String(prev.report_id) !== id) return prev;
                return {
                  ...prev,
                  status: msg.status || prev.status,
                  team_name: msg.rescue_team_name || prev.team_name,
                  team_phone: msg.rescue_team_phone || prev.team_phone,
                  team_id: msg.rescue_team_id || prev.team_id
                };
              });

              fetchTracking(true);
            }
          } catch (e) {
            console.error('Error processing WebSocket message:', e);
          }
        };

        ws.onclose = () => {
          if (isUnmounted) return;
          setWsConnected(false);
          if (pingInterval) clearInterval(pingInterval);
          reconnectTimeout = setTimeout(connectWebSocket, 3000);
        };

        ws.onerror = () => {
          if (isUnmounted) return;
          setWsConnected(false);
          ws.close();
        };
      } catch (err) {
        console.error('Failed to establish WebSocket:', err);
      }
    };

    // Load the case before applying live positions to it.
    void fetchTracking(false).then(connectWebSocket);

    // Fallback polling every 5 seconds in case WebSocket is blocked
    const intervalId = setInterval(() => {
      fetchTracking(true);
    }, 5000);

    return () => {
      isUnmounted = true;
      if (pingInterval) clearInterval(pingInterval);
      if (socket) socket.close();
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      clearInterval(intervalId);
    };
  }, [id, fetchTracking]);

  return { trackingData, loading, error, refreshing, wsConnected, isOnline, fetchTracking };
}
