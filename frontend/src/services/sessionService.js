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

  updateStatus(id, status) {
    return api.patch(`/sessions/${id}/status`, { status });
  },

  getClasses() {
    return api.get('/classes');
  },

  getSubjects() {
    return api.get('/subjects');
  }
};
