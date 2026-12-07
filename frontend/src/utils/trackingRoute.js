import { calculateExactDistanceKm } from './constants';

export const ARRIVAL_RADIUS_KM = 0.025;
export const ROUTE_CONNECTION_KM = 0.12;

export function createTrackingRoute(destinationKey, route) {
  const points = route?.geometry?.coordinates;
  if (!Array.isArray(points) || points.length < 2 || !Number.isFinite(route.distance)
      || !Number.isFinite(route.duration) || points.some((point) => !Array.isArray(point)
        || !Number.isFinite(point[0]) || !Number.isFinite(point[1]))) {
    return null;
  }

  const coordinates = points.map(([lng, lat]) => [lat, lng]);
  const remainingKm = new Array(coordinates.length).fill(0);
  for (let index = coordinates.length - 2; index >= 0; index--) {
    remainingKm[index] = remainingKm[index + 1] + calculateExactDistanceKm(...coordinates[index], ...coordinates[index + 1]);
  }
  if (remainingKm[0] === 0) return null;
  return { destinationKey, coordinates, remainingKm, distanceKm: route.distance / 1000, durationMinutes: route.duration / 60 };
}

export function projectOntoRoute(route, position) {
  const [lat, lng] = position;
  const longitudeScale = Math.cos(lat * Math.PI / 180);
  const points = route.coordinates;
  let nearest = null;
  let smallestDistance = Infinity;

  for (let index = 0; index < points.length - 1; index++) {
    const [startLat, startLng] = points[index];
    const [endLat, endLng] = points[index + 1];
    const deltaLat = endLat - startLat;
    const deltaLng = (endLng - startLng) * longitudeScale;
    const lengthSquared = deltaLat ** 2 + deltaLng ** 2;
    const alongSegment = lengthSquared
      ? ((lat - startLat) * deltaLat + (lng - startLng) * longitudeScale * deltaLng) / lengthSquared
      : 0;
    const fraction = Math.max(0, Math.min(1, alongSegment));
    const pointLat = startLat + deltaLat * fraction;
    const pointLng = startLng + (endLng - startLng) * fraction;
    const distance = (lat - pointLat) ** 2 + ((lng - pointLng) * longitudeScale) ** 2;
    if (distance < smallestDistance) {
      smallestDistance = distance;
      nearest = { index, fraction, point: [pointLat, pointLng] };
    }
  }

  const { index, fraction, point } = nearest;
  const remainingKm = route.remainingKm[index] * (1 - fraction) + route.remainingKm[index + 1] * fraction;
  return { ...nearest, remainingKm, offsetKm: calculateExactDistanceKm(...position, ...point) };
}

export function remainingRouteCoordinates(route, projection, position, destination) {
  return route && projection.offsetKm <= ROUTE_CONNECTION_KM
    ? [position, projection.point, ...route.coordinates.slice(projection.index + 1), destination]
    : [position, destination];
}

export function vehicleMotionPath(start, end, route) {
  const from = route && projectOntoRoute(route, start);
  const to = route && projectOntoRoute(route, end);
  const followsRoad = from && from.offsetKm < ARRIVAL_RADIUS_KM && to.offsetKm < ARRIVAL_RADIUS_KM
    && to.remainingKm < from.remainingKm;
  const points = followsRoad
    ? [start, from.point, ...route.coordinates.slice(from.index + 1, to.index + 1), to.point, end]
    : [start, end];
  return createMotionPath(points);
}

export function createMotionPath(points) {
  const distances = [0];
  for (let index = 1; index < points.length; index++) {
    distances.push(distances[index - 1] + calculateExactDistanceKm(...points[index - 1], ...points[index]));
  }
  return { points, distances };
}

export function positionAlongMotion({ points, distances }, progress) {
  if (progress >= 1) return points.at(-1);
  const distance = distances.at(-1) * progress;
  const nextIndex = distances.findIndex((value) => value > distance);
  if (nextIndex < 1) return points.at(-1);
  const fraction = (distance - distances[nextIndex - 1]) / (distances[nextIndex] - distances[nextIndex - 1]);
  return points[nextIndex - 1].map((value, axis) => value + (points[nextIndex][axis] - value) * fraction);
}
