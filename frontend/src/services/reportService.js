import api from './api';

export const reportService = {
  async download(path) {
    const response = await api.get(path.replace(/^\/api\/v1/, ''), { responseType: 'blob' });
    const url = URL.createObjectURL(response.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = response.headers['content-disposition']?.match(/filename=([^;]+)/)?.[1] || 'diem-danh.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },

  getSummary() {
    return api.get('/reports/attendance-summary');
  },

  getSystemConfig() {
    return api.get('/reports/system-config');
  },

  updateSystemConfig(data) {
    return api.patch('/reports/system-config', data);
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
