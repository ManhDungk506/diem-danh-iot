import api from './api';

export const sessionService = {
  getSessions(params = {}) {
    return api.get('/sessions', { params });
  },

  getSession(id) {
    return api.get(`/sessions/${id}`);
  },

  createSession(data) {
    return api.post('/sessions', data);
  },

  openEarly(id) {
    return api.post(`/sessions/${id}/open-early`);
  },

  updateStatus(id, status, confirmIncomplete = false) {
    return api.patch(`/sessions/${id}/status`, { status, confirm_incomplete: confirmIncomplete });
  },

  getRoster(id) {
    return api.get(`/sessions/${id}/roster`);
  },

  getSchedules() {
    return api.get('/schedules');
  },

  saveSchedule(data) {
    return data.id ? api.put(`/schedules/${data.id}`, data) : api.post('/schedules', data);
  },

  deleteSchedule(id) {
    return api.delete(`/schedules/${id}`);
  },

  deleteSubject(id) {
    return api.delete(`/subjects/${id}`);
  },

  createClass(data) {
    return api.post('/classes', data);
  },

  getClasses() {
    return api.get('/classes');
  },

  getSubjects() {
    return api.get('/subjects');
  }
};
