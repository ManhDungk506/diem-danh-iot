import api from './api';

export const reportService = {
  getSummary() {
    return api.get('/reports/attendance-summary');
  },

  getExportUrl(sessionId) {
    if (sessionId) {
      return `/api/v1/reports/export?session_id=${sessionId}`;
    }
    return '/api/v1/reports/export';
  }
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
  }
};
