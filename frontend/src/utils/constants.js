export const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';

export const ANIMAL_TYPES = [
  { label: '🐕 Dog', value: 'Dog' },
  { label: '🐈 Cat', value: 'Cat' },
  { label: '🐄 Cow', value: 'Cow' },
  { label: '🐃 Buffalo', value: 'Buffalo' },
  { label: '🐐 Goat', value: 'Goat' },
  { label: '🐑 Sheep', value: 'Sheep' },
  { label: '🐎 Horse', value: 'Horse' },
  { label: '🫏 Donkey', value: 'Donkey' },
  { label: '🐔 Chicken', value: 'Chicken' },
  { label: '🐖 Pig', value: 'Pig' },
  { label: '🐇 Rabbit', value: 'Rabbit' },
  { label: '🦆 Duck', value: 'Duck' },
  { label: '🕊️ Bird', value: 'Bird' },
  { label: '🐒 Monkey', value: 'Monkey' },
  { label: '🐾 Other Species', value: 'Other' }
];

export const SEVERITY_LEVELS = [
  { label: 'Critical Emergency', value: 'critical', color: '#ef4444' },
  { label: 'High Urgency', value: 'high', color: '#f97316' },
  { label: 'Medium Priority', value: 'medium', color: '#f59e0b' },
  { label: 'Low / Minor Concern', value: 'low', color: '#64748b' }
];

export const REPORT_STATUSES = [
  { label: 'Pending Dispatch', value: 'pending', badgeClass: 'status-pending' },
  { label: 'Pending Dispatch', value: 'pending_dispatch', badgeClass: 'status-pending' },
  { label: 'Rescue Accepted', value: 'accepted', badgeClass: 'status-assigned' },
  { label: 'Rescue Unit Assigned', value: 'assigned', badgeClass: 'status-assigned' },
  { label: 'On The Way', value: 'on_the_way', badgeClass: 'status-in_progress' },
  { label: 'En Route to Animal', value: 'en_route', badgeClass: 'status-in_progress' },
  { label: 'Arrived on Scene', value: 'arrived', badgeClass: 'status-in_progress' },
  { label: 'Rescue In Progress', value: 'rescue_in_progress', badgeClass: 'status-in_progress' },
  { label: 'Rescue In Progress', value: 'in_progress', badgeClass: 'status-in_progress' },
  { label: 'Animal Rescued!', value: 'animal_rescued', badgeClass: 'status-rescued' },
  { label: 'Animal Rescued!', value: 'rescued', badgeClass: 'status-rescued' },
  { label: 'Rescue Completed', value: 'completed', badgeClass: 'status-rescued' },
  { label: 'Case Closed', value: 'closed', badgeClass: 'status-closed' }
];

export const getReportStatus = (status) => {
  const found = REPORT_STATUSES.find(s => s.value === status);
  if (found) return found;
  return { label: status?.replace(/_/g, ' ').toUpperCase() || 'Unknown', value: status, badgeClass: 'status-pending' };
};

export const calculateExactDistanceKm = (lat1, lon1, lat2, lon2) => {
  if (lat1 == null || lon1 == null || lat2 == null || lon2 == null) return null;
  const R = 6371; // Earth radius in km
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
};

export const calculateDistanceKm = (lat1, lon1, lat2, lon2) => {
  const d = calculateExactDistanceKm(lat1, lon1, lat2, lon2);
  if (d == null) return null;
  return Math.round(d * 10) / 10;
};

export const calculateEta = (distanceKm, avgSpeedKmh = 35) => {
  if (distanceKm == null || isNaN(distanceKm)) return null;
  if (distanceKm <= 0.05) return 1;
  const minutes = Math.round((distanceKm / avgSpeedKmh) * 60);
  return Math.max(1, minutes);
};

export const parseUtcDate = (dateString) => {
  if (!dateString) return null;
  if (dateString instanceof Date) return dateString;
  const s = String(dateString).trim();
  // Backend stores naive UTC timestamps without 'Z'; append 'Z' if no timezone indicator is present
  const hasTz = /([Zz]|[+-]\d{2}:?\d{2})$/.test(s);
  const iso = s.includes(' ') && !s.includes('T') ? s.replace(' ', 'T') : s;
  const parsed = new Date(hasTz ? iso : `${iso}Z`);
  return isNaN(parsed.getTime()) ? new Date(s) : parsed;
};

export const formatRelativeTime = (dateString) => {
  const date = parseUtcDate(dateString);
  if (!date) return '';
  const now = new Date();
  const diffInSeconds = Math.floor((now - date) / 1000);
  if (diffInSeconds < 60) return 'Just now';
  const diffInMinutes = Math.floor(diffInSeconds / 60);
  if (diffInMinutes < 60) return `${diffInMinutes}m ago`;
  const diffInHours = Math.floor(diffInMinutes / 60);
  if (diffInHours < 24) return `${diffInHours}h ago`;
  const diffInDays = Math.floor(diffInHours / 24);
  return `${diffInDays}d ago`;
};

// No hardcoded default coordinates — map center is derived from actual report
// locations or the user's browser geolocation. Null signals "not yet known".
export const DEFAULT_MAP_CENTER = null;
export const DEFAULT_MAP_ZOOM = 12;

