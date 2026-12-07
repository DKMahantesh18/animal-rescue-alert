import { useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { reportService } from '../../services/reportService';
import { parseUtcDate } from '../../utils/constants';
import { canOpenLiveRescue, rememberLiveRescue } from '../../utils/rescueProgress';

export default function CitizenTrackingHandoff() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, loading, isRescueTeam } = useAuth();
  const citizenId = !loading && !isRescueTeam ? user?.id : null;

  useEffect(() => {
    if (citizenId == null || pathname !== '/home') return;

    let cancelled = false;
    let checking = false;
    const checkAssignments = async () => {
      if (checking || cancelled || document.hidden) return;
      checking = true;
      try {
        const reports = await reportService.getReports({ my_reports_only: true });
        if (cancelled) return;
        const active = reports.filter((report) =>
          report.reporter_id === citizenId && canOpenLiveRescue(report.status, report.assigned_team_id)
        );
        active.sort((a, b) => (
          (parseUtcDate(b.accepted_at || b.updated_at)?.getTime() || 0) -
          (parseUtcDate(a.accepted_at || a.updated_at)?.getTime() || 0)
        ));
        const [next] = active.filter((report) => rememberLiveRescue(citizenId, report));
        if (next) {
          cancelled = true;
          navigate('/my-reports');
        }
      } catch {
        // The next check will retry after a temporary connection failure.
      } finally {
        checking = false;
      }
    };

    void checkAssignments();
    const timer = setInterval(checkAssignments, 3000);
    document.addEventListener('visibilitychange', checkAssignments);
    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener('visibilitychange', checkAssignments);
    };
  }, [citizenId, pathname, navigate]);

  return null;
}
