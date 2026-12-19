import api from './api';

export const sessionService = {
  getSessions(params = {}) {
    return api.get('/sessions', { params });
  },

  getSession(id) {
    return api.get(`/sessions/${id}`);
  },

  getSessionRoster(id) {
    return api.get(`/sessions/${id}/roster`);
  },

  createSession(data) {
    return api.post('/sessions', data);
  },

  updateStatus(id, status) {
    return api.patch(`/sessions/${id}/status`, { status });
  },

  adjustAttendance(sessionId, studentId, data) {
    return api.patch(`/sessions/${sessionId}/roster/${studentId}`, data);
  },

  getLecturers() { return api.get("/administration/lecturers"); },
  updateClass(id, data) { return api.put(`/classes/${id}`, data); },
  updateSubject(id, data) { return api.put(`/subjects/${id}`, data); },
  updateCourse(id, data) { return api.put(`/courses/${id}`, data); },

  getClasses() {
    return api.get('/classes');
  },

  createClass(data) {
    return api.post('/classes', data);
  },

  getSubjects() {
    return api.get('/subjects');
  },

  createSubject(data) {
    return api.post('/subjects', data);
  },

  getCourses() {
    return api.get('/courses');
  },

  createCourse(data) {
    return api.post('/courses', data);
  },

  getCourseStudents(courseId) {
    return api.get(`/courses/${courseId}/students`);
  },

  enrollStudents(courseId, studentIds) {
    return api.post(`/courses/${courseId}/enroll`, { student_ids: studentIds });
  },

  unenrollStudent(courseId, studentId) {
    return api.delete(`/courses/${courseId}/enroll/${studentId}`);
  },
};
