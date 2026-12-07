import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { rescueService } from '../services/rescueService';
import { parseUtcDate } from '../utils/constants';
import { useAuth } from './AuthContext';

const RescueGpsContext = createContext(null);
const GPS_OPTIONS = { enableHighAccuracy: true, maximumAge: 0, timeout: 15000 };
const MIN_SEND_INTERVAL = 3500;
const REFRESH_INTERVAL = 12000;

function storeTracking(id, enabled, key) {
  try {
    const ids = new Set(JSON.parse(sessionStorage.getItem(key) || '[]'));
    if (enabled) ids.add(id);
    else ids.delete(id);
    sessionStorage.setItem(key, JSON.stringify([...ids]));
  } catch {
    // Location sharing still works when browser storage is unavailable.
  }
}

function clearTracking(tracking) {
  if (tracking.watchId != null) navigator.geolocation.clearWatch(tracking.watchId);
  clearInterval(tracking.timer);
}

function RescueGpsSession({ owner, children }) {
  const [missions, setMissions] = useState({});
  const watches = useRef(new Map());
  const storageKey = `rescue.gps.${owner}`;

  const stop = useCallback((reportId, error = '') => {
    const id = Number(reportId);
    const tracking = watches.current.get(id);
    if (tracking) clearTracking(tracking);
    watches.current.delete(id);
    if (owner) storeTracking(id, false, storageKey);
    setMissions((current) => {
      if (!current[id] && !error) return current;
      const next = { ...current };
      if (error) next[id] = { active: false, error };
      else delete next[id];
      return next;
    });
  }, [owner, storageKey]);

  const start = useCallback((reportId) => {
    const id = Number(reportId);
    if (!owner || !Number.isInteger(id) || id <= 0 || watches.current.has(id)) return;
    if (!window.isSecureContext || !navigator.geolocation) {
      const message = !window.isSecureContext
        ? 'Open the site over trusted HTTPS or on localhost to share GPS.'
        : 'This browser does not provide location access.';
      stop(id, message);
      return;
    }

    const tracking = { pending: null, inFlight: false, lastSent: 0, lastFix: Date.now(), lastFixTime: 0, refreshing: false };
    watches.current.set(id, tracking);
    storeTracking(id, true, storageKey);
    const isCurrent = () => watches.current.get(id) === tracking;
    const update = (state) => {
      if (isCurrent()) {
        setMissions((current) => ({ ...current, [id]: { ...current[id], ...state } }));
      }
    };
    setMissions((current) => ({ ...current, [id]: { active: true, error: '' } }));

    const sendFix = async () => {
      if (!isCurrent() || !tracking.pending || tracking.inFlight || Date.now() - tracking.lastSent < MIN_SEND_INTERVAL) return;
      const payload = tracking.pending;
      tracking.pending = null;
      tracking.inFlight = true;
      tracking.lastSent = Date.now();
      try {
        const saved = await rescueService.updateRescueLocation(id, payload);
        update({
          lat: saved.team_latitude, lng: saved.team_longitude,
          accuracy: saved.team_accuracy, updatedAt: parseUtcDate(saved.last_location_update),
          error: '',
        });
      } catch (requestError) {
        if (!isCurrent()) return;
        const { status, data } = requestError.response || {};
        const detail = typeof data?.detail === 'string' ? data.detail : '';
        if ([401, 403, 404, 409].includes(status)) {
          stop(id, detail || 'Location sharing stopped because this mission is unavailable.');
        } else if (status === 400 || status === 422) {
          update({ error: detail || 'The server rejected the GPS fix. Waiting for a new fix.' });
        } else {
          tracking.pending ??= payload;
          update({ error: 'Could not send GPS. Retrying when the connection recovers.' });
        }
      } finally {
        tracking.inFlight = false;
      }
    };

    const onPosition = ({ coords, timestamp }) => {
      if (!isCurrent()) return;
      const { latitude, longitude, accuracy } = coords;
      if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || (latitude === 0 && longitude === 0)) return;
      if (accuracy > 2000) {
        update({ error: 'GPS signal is too weak. Waiting for a more accurate fix.' });
        return;
      }
      const fixTime = Number.isFinite(timestamp) ? timestamp : Date.now();
      if (fixTime < tracking.lastFixTime) return;
      tracking.lastFixTime = fixTime;
      tracking.lastFix = Date.now();
      tracking.pending = { latitude, longitude, accuracy, timestamp: new Date(fixTime).toISOString() };
      void sendFix();
    };
    const onError = (error) => {
      if (!isCurrent()) return;
      if (error.code === 1) {
        stop(id, 'Location permission was denied. Allow it in browser settings, then start sharing again.');
      } else {
        update({ error: 'Waiting for a GPS fix. Check that location services are on.' });
      }
    };
    tracking.watchId = navigator.geolocation.watchPosition(onPosition, onError, GPS_OPTIONS);
    tracking.timer = setInterval(() => {
      void sendFix();
      if (tracking.refreshing || Date.now() - tracking.lastFix < REFRESH_INTERVAL) return;
      tracking.refreshing = true;
      const finish = (callback) => (result) => {
        tracking.refreshing = false;
        tracking.lastFix = Date.now();
        callback(result);
      };
      navigator.geolocation.getCurrentPosition(finish(onPosition), finish(onError), GPS_OPTIONS);
    }, 1000);
  }, [owner, stop, storageKey]);

  useEffect(() => {
    let cancelled = false;
    setMissions({});
    if (owner) {
      try {
        const ids = new Set(JSON.parse(sessionStorage.getItem(storageKey) || '[]'));
        if (ids.size) {
          rescueService.getMyRequests().then((assigned) => {
            if (cancelled) return;
            for (const mission of assigned) {
              if (ids.has(mission.id) && !['rescued', 'animal_rescued', 'completed', 'closed'].includes(mission.status)) {
                start(mission.id);
              }
            }
          }).catch(() => {});
        }
      } catch {
        // An unavailable browser session has no sharing preferences to restore.
      }
    }
    return () => {
      cancelled = true;
      watches.current.forEach(clearTracking);
      watches.current.clear();
    };
  }, [owner, start, storageKey]);

  return <RescueGpsContext.Provider value={{ missions, start, stop }}>{children}</RescueGpsContext.Provider>;
}

export function RescueGpsProvider({ children }) {
  const { user, loading, isRescueTeam } = useAuth();
  const owner = !loading && isRescueTeam ? user.id : null;
  return <RescueGpsSession owner={owner}>{children}</RescueGpsSession>;
}

export const useRescueGps = () => useContext(RescueGpsContext);
