import API from './api';

export const reportService = {
  createReport: async (formData) => {
    const response = await API.post('/reports', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  classifyImage: async (formData) => {
    const response = await API.post('/reports/classify', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  getReports: async (filters = {}) => {
    const params = new URLSearchParams();
    if (filters.animal_type) params.append('animal_type', filters.animal_type);
    if (filters.severity) params.append('severity', filters.severity);
    if (filters.status) params.append('status', filters.status);
    if (filters.my_reports_only) params.append('my_reports_only', 'true');

    const response = await API.get(`/reports?${params.toString()}`);
    return response.data;
  },

  getReportById: async (id) => {
    const response = await API.get(`/reports/${id}`);
    return response.data;
  },

  updateReportStatus: async (id, statusData) => {
    const response = await API.patch(`/reports/${id}/status`, statusData);
    return response.data;
  },

  reverseGeocode: async (lat, lng) => {
    const response = await API.get(`/reports/reverse-geocode?lat=${lat}&lng=${lng}`);
    return response.data;
  },

  getRescueTracking: async (id) => {
    const response = await API.get(`/rescue/requests/${id}/tracking`);
    return response.data;
  },

  getTimeline: async (id) => {
    const response = await API.get(`/reports/${id}/timeline`);
    return response.data;
  },

  getNearbyTeams: async (id) => {
    const response = await API.get(`/rescue/requests/${id}/nearby-teams`);
    return response.data;
  }
};
