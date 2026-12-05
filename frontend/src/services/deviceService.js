import api from './api';

export const deviceService = {
  getDevices() {
    return api.get('/devices');
  },

  createDevice(data) {
    return api.post('/devices', data);
  },

  assignSession(deviceId, sessionId) {
    return api.patch(`/devices/${deviceId}/session`, {
      session_id: sessionId ? parseInt(sessionId, 10) : null,
    });
  },

  sendHeartbeat(deviceCode) {
    return api.post('/devices/heartbeat', { device_code: deviceCode });
  },
};
