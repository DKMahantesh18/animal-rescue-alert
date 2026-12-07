import axios from 'axios';

const configuredApi = new URL(import.meta.env.VITE_API_URL || '/api', window.location.origin);
const loopbackHosts = ['localhost', '127.0.0.1', '[::1]'];
const useLocalProxy = loopbackHosts.includes(configuredApi.hostname)
  && (!loopbackHosts.includes(window.location.hostname)
    || (window.location.protocol === 'https:' && configuredApi.protocol === 'http:'));

const API = axios.create({
  baseURL: useLocalProxy ? configuredApi.pathname : configuredApi.href,
});

// Move an existing sign-in into this tab so separate accounts can stay open together.
const legacyToken = localStorage.getItem('token');
if (legacyToken && !sessionStorage.getItem('token')) {
  sessionStorage.setItem('token', legacyToken);
  const legacyUser = localStorage.getItem('user');
  if (legacyUser) sessionStorage.setItem('user', legacyUser);
}
localStorage.removeItem('token');
localStorage.removeItem('user');

export function trackingSocketUrl(path) {
  const endpoint = new URL(API.defaults.baseURL, window.location.origin);
  const url = new URL(path, endpoint);
  url.protocol = endpoint.protocol === 'https:' ? 'wss:' : 'ws:';
  return url.href;
}

// Request Interceptor: Attach JWT token if available
API.interceptors.request.use(
  (config) => {
    const token = sessionStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response Interceptor: Handle auth errors
API.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // Clear token if expired or unauthorized
      const token = sessionStorage.getItem('token');
      if (token && error.config?.headers?.Authorization === `Bearer ${token}`) {
        sessionStorage.removeItem('token');
        sessionStorage.removeItem('user');
      }
    }
    return Promise.reject(error);
  }
);

export default API;
