const statusSteps = {
  accepted: 1,
  assigned: 1,
  on_the_way: 2,
  ontheway: 2,
  en_route: 2,
  enroute: 2,
  arrived: 3,
  rescue_in_progress: 4,
  in_progress: 4,
  animal_rescued: 5,
  rescued: 5,
  completed: 5,
  closed: 5,
};

export const getRescueStep = (status) => statusSteps[status?.trim().toLowerCase()] ?? 0;

export function canOpenLiveRescue(status, teamId) {
  const step = getRescueStep(status);
  return teamId != null && step > 0 && step < 5;
}

const viewedInPage = new Set();

export function rememberLiveRescue(userId, report) {
  if (userId == null) return false;
  const reportId = report.id ?? report.report_id;
  const key = `rescue-alert:tracking:${userId}:${reportId}:${report.created_at || ''}`;
  if (viewedInPage.has(key)) return false;
  viewedInPage.add(key);
  try {
    if (sessionStorage.getItem(key)) return false;
    sessionStorage.setItem(key, '1');
  } catch {
    // The current page still remembers the handoff if storage is unavailable.
  }
  return true;
}
