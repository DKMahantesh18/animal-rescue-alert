import { useEffect, useMemo, useRef, useState } from 'react';
import { calculateEta, calculateExactDistanceKm } from '../utils/constants';
import { ARRIVAL_RADIUS_KM, ROUTE_CONNECTION_KM, createTrackingRoute, projectOntoRoute } from '../utils/trackingRoute';

const REROUTE_INTERVAL_MS = 8000;

export function useTrackingRoute(animalLat, animalLng, vehicleLat, vehicleLng, accuracy, isDemo, sharedRoute, publishRoute) {
  const [route, setRoute] = useState(null);
  const [retryVersion, setRetryVersion] = useState(0);
  const request = useRef(null);
  const lastRequest = useRef(null);
  const retryTimer = useRef(null);
  const isShared = sharedRoute !== undefined;
  const destinationKey = `${animalLat},${animalLng},${isShared ? '' : isDemo}`;
  const straightKm = [animalLat, animalLng, vehicleLat, vehicleLng].every(Number.isFinite)
    ? calculateExactDistanceKm(vehicleLat, vehicleLng, animalLat, animalLng)
    : null;
  const atSameSpot = straightKm != null && straightKm < ARRIVAL_RADIUS_KM;
  const publishedRoute = useMemo(() => createTrackingRoute(destinationKey, sharedRoute), [destinationKey, sharedRoute]);
  const currentRoute = straightKm == null ? null : isShared ? publishedRoute
    : route?.destinationKey === destinationKey ? route : null;
  const projection = useMemo(() => currentRoute && projectOntoRoute(currentRoute, [vehicleLat, vehicleLng]),
    [currentRoute, vehicleLat, vehicleLng]);

  useEffect(() => () => {
    request.current?.abort();
    clearTimeout(retryTimer.current);
    request.current = null;
    lastRequest.current = null;
  }, [destinationKey, publishRoute]);

  useEffect(() => {
    if (straightKm == null || atSameSpot || request.current || (isShared && !publishRoute)) return;
    const offRouteKm = Math.max(0.055, Math.min(0.085, (accuracy || 0) / 1000));
    if (projection && projection.offsetKm <= offRouteKm) return;

    const now = Date.now();
    const previous = lastRequest.current;
    if (previous && (now - previous.time < REROUTE_INTERVAL_MS || (currentRoute &&
        calculateExactDistanceKm(vehicleLat, vehicleLng, previous.lat, previous.lng) < 0.025))) return;

    const controller = new AbortController();
    request.current = controller;
    lastRequest.current = { time: now, lat: vehicleLat, lng: vehicleLng };
    const timeout = setTimeout(() => controller.abort(), 6000);
    const loadRoute = async () => {
      let loaded = false;
      try {
        const url = `https://router.project-osrm.org/route/v1/driving/${vehicleLng},${vehicleLat};${animalLng},${animalLat}?overview=full&geometries=geojson`;
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) return;
        const result = await response.json();
        const candidate = result?.routes?.[0];
        const next = createTrackingRoute(destinationKey, candidate);
        if (!next || controller.signal.aborted) return;
        if (isShared) {
          const { geometry, distance, duration } = candidate;
          await publishRoute({ geometry: { coordinates: geometry.coordinates }, distance, duration }, controller.signal);
        } else {
          setRoute(next);
        }
        loaded = true;
      } catch {
        // Preserve the last road geometry until a later fix can reroute.
      } finally {
        clearTimeout(timeout);
        if (request.current === controller) {
          request.current = null;
          clearTimeout(retryTimer.current);
          if (!loaded) {
            retryTimer.current = setTimeout(() => {
              lastRequest.current = null;
              setRetryVersion((version) => version + 1);
            }, REROUTE_INTERVAL_MS);
          }
        }
      }
    };
    void loadRoute();
  }, [accuracy, animalLat, animalLng, atSameSpot, currentRoute, destinationKey, isShared, projection, publishRoute, retryVersion, straightKm, vehicleLat, vehicleLng]);

  const isRoadRoute = Boolean(!atSameSpot && projection && projection.offsetKm <= ROUTE_CONNECTION_KM);
  const remainingFraction = isRoadRoute ? projection.remainingKm / currentRoute.remainingKm[0] : 0;
  const distanceKm = straightKm == null ? null : atSameSpot ? 0
    : Math.round((isRoadRoute ? currentRoute.distanceKm * remainingFraction + projection.offsetKm : straightKm) * 10) / 10;
  const etaSeconds = isRoadRoute ? Math.max(1, Math.round(currentRoute.durationMinutes * remainingFraction * 60)) : null;
  const etaMinutes = etaSeconds != null ? Math.ceil(etaSeconds / 60) : calculateEta(distanceKm);

  return { route: currentRoute, projection, distanceKm, etaMinutes, etaSeconds, isRoadRoute, atSameSpot };
}
