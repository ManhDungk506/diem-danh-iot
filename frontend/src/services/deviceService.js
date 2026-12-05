import api from './api';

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
