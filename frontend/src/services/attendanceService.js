import api from './api';

export const attendanceService = {
  getRecords(params = {}) {
    return api.get('/attendance', { params });
  },

  getSessionAttendance(sessionId) {
    return api.get(`/attendance/sessions/${sessionId}`);
  },

  getLogs(params = {}) {
    return api.get('/attendance/logs', { params });
  },

};
