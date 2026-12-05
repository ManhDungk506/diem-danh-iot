import api from './api';

export const reportService = {
  getSummary() {
    return api.get('/reports/attendance-summary');
  },

  getSessionExportUrl(sessionId) {
    return `/api/v1/reports/session/${sessionId}/export`;
  },

  getExportUrl(params = {}) {
    if (typeof params === 'string' || typeof params === 'number') {
      return params ? `/api/v1/reports/export?session_id=${params}` : '/api/v1/reports/export';
    }
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        qs.append(k, v);
      }
    });
    const query = qs.toString();
    return query ? `/api/v1/reports/export?${query}` : '/api/v1/reports/export';
  },
};

export const deviceService = {
  getDevices() {
    return api.get('/devices');
  },

  createDevice(data) {
    return api.post('/devices', data);
  },

  sendHeartbeat(deviceCode) {
    return api.post('/devices/heartbeat', { device_code: deviceCode });
  },
};
