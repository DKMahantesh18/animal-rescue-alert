import API from './api';

export const rescueService = {
  getTeams: async () => {
    const response = await API.get('/rescue/teams');
    return response.data;
  },

  createTeam: async (teamData) => {
    const response = await API.post('/rescue/teams', teamData);
    return response.data;
  },

  updateTeam: async (teamId, teamData) => {
    const response = await API.patch(`/rescue/teams/${teamId}`, teamData);
    return response.data;
  },

  getDashboardStats: async () => {
    const response = await API.get('/rescue/dashboard-stats');
    return response.data;
  },

  getPendingRequests: async ({ includeUnavailable = false } = {}) => {
    const response = await API.get('/rescue/requests', {
      params: { include_unavailable: includeUnavailable }
    });
    return response.data;
  },

  getMyRequests: async () => {
    const response = await API.get('/rescue/my-requests');
    return response.data;
  },

  acceptRequest: async (reportId) => {
    const response = await API.post(`/reports/${reportId}/accept`);
    return response.data;
  },

  updateRescueStatus: async (rescueId, status) => {
    const response = await API.patch(`/rescues/${rescueId}/status`, { status });
    return response.data;
  },

  updateRescueLocation: async (rescueId, coords, signal) => {
    const response = await API.post(`/rescues/${rescueId}/location`, coords, { timeout: 10000, signal });
    return response.data;
  },

  getRescueTracking: async (rescueId) => {
    const response = await API.get(`/rescues/${rescueId}/tracking`);
    return response.data;
  },

  updateRescueRoute: async (rescueId, route, signal) => {
    const response = await API.put(`/rescues/${rescueId}/route`, route, { signal });
    return response.data;
  },

  getRescueDetails: async (rescueId) => {
    const response = await API.get(`/rescues/${rescueId}`);
    return response.data;
  },

  getSmsStatus: async () => {
    const response = await API.get('/sms/status');
    return response.data;
  },

  getSmsDispatches: async (reportId = null) => {
    const url = reportId ? `/sms/dispatches/${reportId}` : '/sms/dispatches';
    const response = await API.get(url);
    return response.data;
  },

  respondToSms: async (payload) => {
    const response = await API.post('/sms/respond', payload);
    return response.data;
  }
};
