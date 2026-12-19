import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft,
  User,
  CreditCard,
  BookOpen,
  Edit3,
  Plus,
  Trash2,
  CheckCircle2,
  AlertCircle,
  X,
} from 'lucide-react';
import { studentService } from '../services/studentService';
import { rfidService } from '../services/rfidService';
import { sessionService } from '../services/sessionService';
import { authService } from '../services/authService';
import { attendanceService } from '../services/attendanceService';
import FaceRegistrationPanel from '../components/FaceRegistrationPanel';
import { extractErrorMessage } from '../utils/errorMapper';

export default function StudentDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [student, setStudent] = useState(null);
  const admin = authService.getCurrentUser()?.role === "admin";
  const [history, setHistory] = useState([]);
  const [rfidCards, setRfidCards] = useState([]);
  const [allCourses, setAllCourses] = useState([]);
  const [classes, setClasses] = useState([]);
  const [selectedCourseId, setSelectedCourseId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const [editOpen, setEditOpen] = useState(false);
  const [editForm, setEditForm] = useState({ full_name: '', email: '', class_id: '', status: 'active' });
  const [savingEdit, setSavingEdit] = useState(false);

  const fetchStudentDetail = useCallback(async () => {
    setLoading(true);
    try {
      const [resSt, resCards, resCourses, resClasses, resHistory] = await Promise.all([
        studentService.getStudent(id),
        admin ? rfidService.getStudentCards(id) : null,
        admin ? sessionService.getCourses() : null,
        admin ? sessionService.getClasses() : null,
        attendanceService.getRecords({ student_id: id, limit: 100 }),
      ]);
      const st = resSt.data;
      setStudent(st);
      if (resCards) setRfidCards(resCards.data);
      if (resCourses) setAllCourses(resCourses.data);
      if (resClasses) setClasses(resClasses.data);
      setHistory(resHistory.data);
      setEditForm({
        full_name: st.full_name || '',
        email: st.email || '',
        class_id: st.class_id ? String(st.class_id) : '',
        status: st.status || 'active',
      });
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tải được hồ sơ sinh viên.'));
    } finally {
      setLoading(false);
    }
  }, [id, admin]);

  useEffect(() => {
    fetchStudentDetail();
  }, [fetchStudentDetail]);

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    setSavingEdit(true);
    setError(null);
    try {
      await studentService.updateStudent(student.id, {
        full_name: editForm.full_name.trim(),
        email: editForm.email.trim(),
        class_id: editForm.class_id ? Number(editForm.class_id) : null,
        status: editForm.status,
      });
      setEditOpen(false);
      setNotice('Đã cập nhật thông tin sinh viên.');
      await fetchStudentDetail();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không lưu được thay đổi.'));
    } finally {
      setSavingEdit(false);
    }
  };

  const handleEnrollCourse = async () => {
    if (!selectedCourseId) return;
    setError(null);
    try {
      await sessionService.enrollStudents(Number(selectedCourseId), [student.id]);
      setSelectedCourseId('');
      setNotice('Đã đăng ký sinh viên vào lớp học phần.');
      await fetchStudentDetail();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể đăng ký học phần.'));
    }
  };

  const handleUnenrollCourse = async (courseId) => {
    if (!courseId || !window.confirm('Gỡ sinh viên khỏi lớp học phần này?')) return;
    setError(null);
    try {
      await sessionService.unenrollStudent(courseId, student.id);
      setNotice('Đã gỡ sinh viên khỏi học phần.');
      await fetchStudentDetail();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể gỡ sinh viên khỏi học phần.'));
    }
  };

  if (loading && !student) {
    return <div className="p-8 text-center text-sm text-slate-500">Đang tải hồ sơ sinh viên...</div>;
  }

  if (!student) {
    return (
      <div className="p-8 text-center space-y-3">
        <p className="text-sm text-rose-600">{error || 'Không tìm thấy sinh viên.'}</p>
        <button onClick={() => navigate('/students')} className="text-xs text-blue-600 underline">
          Quay lại danh sách
        </button>
      </div>
    );
  }

  const enrolledIds = new Set((student.enrolled_courses || []).map((c) => c.course_id).filter(Boolean));
  const availableCourses = allCourses.filter((c) => !enrolledIds.has(c.id));

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={() => navigate('/students')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-blue-600"
        >
          <ArrowLeft className="w-4 h-4" />
          Quay lại Quản lý sinh viên
        </button>

        {admin && <button
          onClick={() => setEditOpen(true)}
          className="px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center gap-1.5"
        >
          <Edit3 className="w-3.5 h-3.5 text-blue-600" />
          Chỉnh sửa thông tin
        </button>}
      </div>

      {error && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* Thẻ thông tin tổng quan */}
      <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-2xl bg-blue-600 text-white flex items-center justify-center shadow-md shadow-blue-600/20">
            <User className="w-7 h-7" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-xl font-bold text-slate-800">{student.full_name}</h2>
              <span className="px-2.5 py-0.5 rounded-lg bg-slate-100 text-slate-700 font-mono text-xs font-bold">
                {student.mssv}
              </span>
              <span
                className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${
                  student.status === 'active'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-rose-50 text-rose-700 border-rose-200'
                }`}
              >
                {student.status}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Email: <span className="text-slate-700">{student.email}</span> · Lớp:{' '}
              <span className="font-semibold text-slate-700">
                {student.class_code ? `${student.class_code} (${student.class_name})` : 'Chưa gán lớp'}
              </span>
            </p>
          </div>
        </div>

        <Link
          to="/rfid-cards"
          className="px-4 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold inline-flex items-center gap-1.5 self-start"
        >
          <CreditCard className="w-4 h-4 text-blue-600" />
          Cấp / Quản lý Thẻ RFID
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Danh sách Thẻ RFID */}
        <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h3 className="font-bold text-slate-800 text-sm flex items-center gap-2">
              <CreditCard className="w-4 h-4 text-blue-600" />
              Thẻ RFID Liên Kết ({rfidCards.length})
            </h3>
          </div>

          {rfidCards.length === 0 ? (
            <p className="text-xs text-slate-400">
              Sinh viên chưa được cấp thẻ MIFARE Classic 1K. Vào mục Quản lý thẻ RFID để cấp trực tiếp qua ESP32-S3.
            </p>
          ) : (
            <div className="space-y-2.5 text-xs">
              {rfidCards.map((c) => (
                <div
                  key={c.id}
                  className="p-3 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-center justify-between"
                >
                  <div>
                    <div className="font-mono font-bold text-slate-800">{c.card_uid}</div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      Cấp lúc: {c.issued_at ? new Date(c.issued_at).toLocaleString('vi-VN') : '—'}
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full border font-semibold ${
                      c.status === 'active'
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : c.status === 'locked'
                        ? 'bg-amber-50 text-amber-700 border-amber-200'
                        : 'bg-rose-50 text-rose-700 border-rose-200'
                    }`}
                  >
                    {c.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Lớp học phần đang theo học */}
        <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h3 className="font-bold text-slate-800 text-sm flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-indigo-600" />
              Học Phần Đang Tham Gia ({student.enrolled_courses?.length || 0})
            </h3>
          </div>

          {admin && <div className="flex gap-2">
            <select
              value={selectedCourseId}
              onChange={(e) => setSelectedCourseId(e.target.value)}
              className="flex-1 px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
            >
              <option value="">-- Chọn học phần để đăng ký --</option>
              {availableCourses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.course_code} - {c.course_name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleEnrollCourse}
              disabled={!selectedCourseId}
              className="px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold flex items-center gap-1 disabled:opacity-40"
            >
              <Plus className="w-3.5 h-3.5" /> Thêm
            </button>
          </div>}

          {(student.enrolled_courses || []).length === 0 ? (
            <p className="text-xs text-slate-400">Sinh viên chưa ghi danh vào lớp học phần nào.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {student.enrolled_courses.map((ec) => (
                <div
                  key={ec.enrollment_id}
                  className="p-3 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-center justify-between gap-2"
                >
                  <div>
                    <div className="font-bold text-slate-800">
                      {ec.course_name || ec.subject_name || 'Học phần'}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {ec.course_code || ec.subject_code} {ec.semester ? `· ${ec.semester}` : ''}
                    </div>
                  </div>
                  {admin && ec.course_id && (
                    <button
                      type="button"
                      onClick={() => handleUnenrollCourse(ec.course_id)}
                      title="Gỡ khỏi học phần"
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Tích hợp đăng ký & quản lý khuôn mặt */}
      {admin && <FaceRegistrationPanel student={student} onUpdated={fetchStudentDetail} />}
      <section className="space-y-3 rounded-2xl border bg-white p-5">
        <h3 className="font-semibold">Lịch sử điểm danh</h3>
        {!history.length && <p>Chưa có bản ghi trong phạm vi được giao.</p>}
        <ul className="divide-y">{history.map((record) => <li key={record.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
          <span>{record.subject_name} · {record.session_code}</span>
          <span>{{ present: "Đúng giờ", late: "Đi muộn", absent: "Vắng mặt", excused: "Có phép" }[record.status] || record.status}</span>
          <time>{new Date(record.attendance_time).toLocaleString('vi-VN')}</time>
        </li>)}</ul>
      </section>

      {/* Modal sửa sinh viên */}
      {editOpen && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl border border-slate-200 shadow-2xl w-full max-w-md p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-slate-800 text-base">Cập Nhật Sinh Viên {student.mssv}</h3>
              <button onClick={() => setEditOpen(false)} className="p-1 text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleSaveEdit} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Họ và Tên</label>
                <input
                  type="text"
                  required
                  value={editForm.full_name}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={editForm.email}
                  onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Lớp</label>
                  <select
                    value={editForm.class_id}
                    onChange={(e) => setEditForm({ ...editForm, class_id: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    <option value="">-- Chưa gán --</option>
                    {classes.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.class_code} - {c.class_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Trạng Thái</label>
                  <select
                    value={editForm.status}
                    onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    <option value="active">Đang học</option>
                    <option value="suspended">Tạm khóa</option>
                    <option value="graduated">Đã tốt nghiệp</option>
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-slate-600"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={savingEdit}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold disabled:opacity-50"
                >
                  {savingEdit ? 'Đang lưu...' : 'Lưu Thay Đổi'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
