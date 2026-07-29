import axios from 'axios';

// Base instance
export const api = axios.create({
  baseURL: '/api',
  withCredentials: true, // Crucial for sending/receiving HttpOnly cookies
  headers: {
    'Content-Type': 'application/json',
  },
});

// Setup interceptors to handle 401s and token refresh automatically
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // If the error is 401 and we haven't already retried
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;

      try {
        // Attempt to refresh the token using the HttpOnly refresh cookie
        await axios.post('/api/auth/refresh', {}, { withCredentials: true });
        
        // If successful, retry the original request
        return api(originalRequest);
      } catch (refreshError) {
        // Refresh failed (token expired or invalid)
        // Just reject the promise so React Query can handle the error state gracefully
        // without causing an infinite page reload loop.
        return Promise.reject(refreshError);
      }
    }

    // Reject for all other errors
    return Promise.reject(error);
  }
);
