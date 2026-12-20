import api from './api';

export const studentService = {
  getStudents(params = {}) {
    return api.get('/students', { params });
  },

  getStudent(id) {
    return api.get(`/students/${id}`);
  },

  createStudent(data) {
    return api.post('/students', data);
  },

  updateStudent(id, data) {
    return api.put(`/students/${id}`, data);
  },

  deleteStudent(id) {
    return api.delete(`/students/${id}`);
  },

  issueCard(studentId) {
    return api.post(`/card-issues/students/${studentId}`);
  },

  getCardIssue(requestId) {
    return api.get(`/card-issues/${requestId}`);
  },

  cancelCardIssue(requestId) {
    return api.delete(`/card-issues/${requestId}`);
  },

  registerFaceUpload(studentId, file) {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/students/${studentId}/face-profile`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  registerFaceBase64(studentId, imageBase64) {
    return api.post(`/students/${studentId}/face-profile/base64`, {
      image_base64: imageBase64,
    });
  },

  getFaceStatus(studentId) {
    return api.get(`/students/${studentId}/face-profile/status`);
  },

  getFacePhoto(studentId, signal) {
    return api.get(`/students/${studentId}/face-profile/photo`, { responseType: 'blob', signal });
  },
};
