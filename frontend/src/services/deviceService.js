import api from './api';

export const deviceService = {
  getDevices(params = {}) {
    return api.get('/devices', { params });
  },

  createDevice(data) {
    return api.post('/devices', data);
  },

  assignSession(deviceId, sessionId) {
    return api.patch(`/devices/${deviceId}/session`, {
      session_id: sessionId ? parseInt(sessionId, 10) : null,
    });
  },

  updateStatus(deviceId, status) {
    return api.patch(`/devices/${deviceId}/status`, { status });
  },

  rotateApiKey(deviceId) {
    return api.post(`/devices/${deviceId}/api-key`);
  },

  getDeviceLogs(params = {}) {
    return api.get('/devices/logs', { params });
  },

  getDebugConfig() {
    return api.get('/devices/debug-config');
  },

  updateDebugConfig(data) {
    return api.patch('/devices/debug-config', data);
  },

  getDebugImageMeta(deviceCode) {
    return api.get(`/devices/${encodeURIComponent(deviceCode)}/debug-image/meta`);
  },

  getDebugCaptures(deviceCode, params = {}) {
    return api.get(`/devices/${encodeURIComponent(deviceCode)}/debug-captures`, { params });
  },

  getDebugImageBlob(deviceCode) {
    return api.get(`/devices/${encodeURIComponent(deviceCode)}/debug-image`, {
      responseType: 'blob',
    });
  },

  fetchApiImageBlob(apiUrl) {
    if (!apiUrl) return Promise.reject(new Error('Missing image URL'));
    const path = apiUrl.replace(/^\/api\/v1/, '');
    return api.get(path, { responseType: 'blob' });
  },

  deleteDebugImage(deviceCode, captureId = null) {
    return api.delete(`/devices/${encodeURIComponent(deviceCode)}/debug-image`, {
      params: captureId ? { capture_id: captureId } : undefined,
    });
  },
};
