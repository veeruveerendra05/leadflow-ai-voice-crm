import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL !== undefined 
  ? import.meta.env.VITE_API_BASE_URL 
  : (typeof window !== 'undefined' && window.location.port === '3000' ? '' : 'http://127.0.0.1:8000');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Interceptor to attach JWT token to every outgoing request
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('leadflow_auth_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Interceptor to handle 401 Unauthorized
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      if (!window.location.pathname.startsWith('/login') && !window.location.pathname.startsWith('/register')) {
        localStorage.removeItem('leadflow_auth_token');
        localStorage.removeItem('leadflow_user_profile');
        window.dispatchEvent(new CustomEvent('auth-token-expired'));
      }
    }
    return Promise.reject(error);
  }
);

/**
 * Authentication API
 */
export const registerUser = async (userData) => {
  const response = await apiClient.post('/api/auth/register', userData);
  if (response.data.access_token) {
    localStorage.setItem('leadflow_auth_token', response.data.access_token);
    localStorage.setItem('leadflow_user_profile', JSON.stringify(response.data.user));
  }
  return response.data;
};

export const loginUser = async (credentials) => {
  const response = await apiClient.post('/api/auth/login', credentials);
  if (response.data.access_token) {
    localStorage.setItem('leadflow_auth_token', response.data.access_token);
    localStorage.setItem('leadflow_user_profile', JSON.stringify(response.data.user));
  }
  return response.data;
};

export const getCurrentUser = async () => {
  const response = await apiClient.get('/api/auth/me');
  localStorage.setItem('leadflow_user_profile', JSON.stringify(response.data));
  return response.data;
};

export const logoutUser = async () => {
  try {
    await apiClient.post('/api/auth/logout');
  } catch (e) {
    console.warn('Logout notification error:', e);
  } finally {
    localStorage.removeItem('leadflow_auth_token');
    localStorage.removeItem('leadflow_user_profile');
  }
};

/**
 * Health & Diagnostics
 */
export const checkBackendHealth = async () => {
  try {
    const startTime = performance.now();
    const response = await apiClient.get('/health');
    const latencyMs = Math.round(performance.now() - startTime);
    return {
      success: true,
      status: response.data.status,
      app: response.data.app,
      database: response.data.database || {},
      latencyMs,
    };
  } catch (error) {
    return {
      success: false,
      status: 'error',
      message: error.message || 'Unable to connect to backend',
      details: error.response?.data || null,
      latencyMs: null,
    };
  }
};

/**
 * Analytics API
 */
export const getAnalytics = async () => {
  const response = await apiClient.get('/api/analytics');
  return response.data;
};

/**
 * Leads API
 */
export const getLeads = async (params = {}) => {
  const queryParams = typeof params === 'number' ? { limit: params } : params;
  const response = await apiClient.get('/api/leads', { params: queryParams });
  return response.data;
};

export const getLeadById = async (id) => {
  const response = await apiClient.get(`/api/leads/${id}`);
  return response.data;
};

export const createLead = async (leadData) => {
  const response = await apiClient.post('/api/leads', leadData);
  return response.data;
};

export const updateLead = async (id, leadData) => {
  const response = await apiClient.put(`/api/leads/${id}`, leadData);
  return response.data;
};

export const deleteLead = async (id) => {
  const response = await apiClient.delete(`/api/leads/${id}`);
  return response.data;
};

/**
 * Follow-ups API
 */
export const getFollowups = async (params = {}) => {
  const response = await apiClient.get('/api/followups', { params });
  return response.data;
};

export const createFollowup = async (fupData) => {
  const response = await apiClient.post('/api/followups', fupData);
  return response.data;
};

export const updateFollowup = async (id, fupData) => {
  const response = await apiClient.put(`/api/followups/${id}`, fupData);
  return response.data;
};

export const markFollowupComplete = async (id) => {
  const response = await apiClient.patch(`/api/followups/${id}/complete`);
  return response.data;
};

export const deleteFollowup = async (id) => {
  const response = await apiClient.delete(`/api/followups/${id}`);
  return response.data;
};

/**
 * Activities API
 */
export const getActivities = async (limit = 50) => {
  const response = await apiClient.get('/api/activities', { params: { limit } });
  return response.data;
};

export const deleteActivity = async (id) => {
  const response = await apiClient.delete(`/api/activities/${id}`);
  return response.data;
};

/**
 * Voice & AI Assistant API
 */
export const processVoice = async (transcript, language = 'auto', context_customer_name = null, context_lead_id = null) => {
  const response = await apiClient.post('/api/voice/process', {
    transcript,
    language,
    context_customer_name,
    context_lead_id,
    client_timestamp: new Date().toISOString(),
  });
  return response.data;
};

export const executeVoice = async (executePayload) => {
  const response = await apiClient.post('/api/voice/execute', executePayload);
  return response.data;
};

export const getVoiceHistory = async (limit = 20) => {
  const response = await apiClient.get('/api/voice/history', { params: { limit } });
  return response.data;
};

/**
 * Customer Notes API
 */
export const getNotes = async (params = {}) => {
  const response = await apiClient.get('/api/notes', { params });
  return response.data;
};

export const getNoteById = async (id) => {
  const response = await apiClient.get(`/api/notes/${id}`);
  return response.data;
};

export const createNote = async (noteData) => {
  const response = await apiClient.post('/api/notes', noteData);
  return response.data;
};

export const updateNote = async (id, noteData) => {
  const response = await apiClient.put(`/api/notes/${id}`, noteData);
  return response.data;
};

export const deleteNote = async (id) => {
  const response = await apiClient.delete(`/api/notes/${id}`);
  return response.data;
};

export const processVoiceNote = async (transcript, language = 'auto') => {
  const response = await apiClient.post('/api/notes/process-voice', { transcript, language });
  return response.data;
};
