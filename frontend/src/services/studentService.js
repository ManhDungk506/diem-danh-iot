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

  previewFaceUpload(id, file) {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/students/${id}/face-profile/preview`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  previewFaceBase64(id, base64Data) {
    return api.post(`/students/${id}/face-profile/preview/base64`, {
      image_base64: base64Data,
    });
  },

  registerFaceUpload(id, file, append = false) {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/students/${id}/face-profile`, formData, {
      params: { append },
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  registerFaceBase64(id, base64Data, append = false) {
    return api.post(`/students/${id}/face-profile/base64`, {
      image_base64: base64Data,
      append,
    });
  },

  deleteFaceProfile(id) {
    return api.delete(`/students/${id}/face-profile`);
  },

  deleteFaceReference(studentId, refId) {
    return api.delete(`/students/${studentId}/face-profile/references/${refId}`);
  },

  fetchReferenceImageBlob(studentId, refId) {
    return api.get(`/students/${studentId}/face-profile/references/${refId}/image`, {
      responseType: 'blob',
    });
  },

  getFaceStatus(id) {
    return api.get(`/students/${id}/face-profile/status`);
  },
};
