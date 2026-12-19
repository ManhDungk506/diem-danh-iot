import api from './api';

export const rfidService = {
  getCards: async (params = {}) => {
    const res = await api.get('/rfid/cards', { params });
    return res.data;
  },

  inspectCardByUid: async (cardUid) => {
    const res = await api.get(`/rfid/cards/by-uid/${encodeURIComponent(cardUid)}`);
    return res.data;
  },

  getStudentCards: async (studentId) => {
    const res = await api.get(`/rfid/students/${studentId}/cards`);
    return res.data;
  },

  lockCard: async (cardId, reason = '') => {
    const res = await api.post(`/rfid/cards/${cardId}/lock`, { reason });
    return res.data;
  },

  unlockCard: async (cardId, reason = '') => {
    const res = await api.post(`/rfid/cards/${cardId}/unlock`, { reason });
    return res.data;
  },

  revokeCard: async (cardId, { reason = '', mark_lost = false } = {}) => {
    const res = await api.post(`/rfid/cards/${cardId}/revoke`, { reason, mark_lost });
    return res.data;
  },

  getHistory: async (params = {}) => {
    const res = await api.get('/rfid/history', { params });
    return res.data;
  },

  createIssuanceJob: async ({ student_id, device_id, action_type = 'issue_new', expires_in_seconds = 90 }) => {
    const res = await api.post('/rfid/jobs', {
      student_id: Number(student_id),
      device_id: Number(device_id),
      action_type,
      expires_in_seconds,
    });
    return res.data;
  },

  getJobs: async (params = {}) => {
    const res = await api.get('/rfid/jobs', { params });
    return res.data;
  },

  getJob: async (jobCode) => {
    const res = await api.get(`/rfid/jobs/${encodeURIComponent(jobCode)}`);
    return res.data;
  },

  cancelJob: async (jobCode) => {
    const res = await api.post(`/rfid/jobs/${encodeURIComponent(jobCode)}/cancel`);
    return res.data;
  },
};
