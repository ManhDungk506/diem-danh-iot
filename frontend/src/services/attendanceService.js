import api from './api';

export const attendanceService = {
  validateQR(mssv, sessionId) {
    return api.post('/attendance/qr/validate', {
      mssv,
      session_id: sessionId ? parseInt(sessionId, 10) : null
    });
  },

  verifyAttendance({ mssv, sessionId, imageBase64, deviceCode = 'DEV_WEBCAM_01', requestId }) {
    return api.post('/attendance/verify', {
      mssv,
      session_id: parseInt(sessionId, 10),
      image_base64: imageBase64,
      device_code: deviceCode,
      request_id: requestId || `REQ_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`
    });
  },

  getRecords(params = {}) {
    return api.get('/attendance', { params });
  },

  getSessionAttendance(sessionId) {
    return api.get(`/attendance/sessions/${sessionId}`);
  },

  getPhoto(recordId, signal) {
    return api.get(`/attendance/${recordId}/photo`, { responseType: 'blob', signal });
  },

  getLogs(params = {}) {
    return api.get('/attendance/logs', { params });
  }
};
