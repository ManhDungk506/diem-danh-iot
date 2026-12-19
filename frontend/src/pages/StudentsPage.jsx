import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Search,
  UserPlus,
  Edit3,
  Camera,
  Trash2,
  Eye,
  CreditCard,
  ShieldCheck,
  ShieldAlert,
  Lock,
  Unlock,
  X,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react';
import { studentService } from '../services/studentService';
import { sessionService } from '../services/sessionService';
import FaceRegistrationPanel from '../components/FaceRegistrationPanel';
import { authService } from '../services/authService';
import { extractErrorMessage } from '../utils/errorMapper';

export default function StudentsPage() {
  const admin = authService.getCurrentUser()?.role === "admin";
  const [students, setStudents] = useState([]);
  const [classes, setClasses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [filterClassId, setFilterClassId] = useState('');
  const [filterFace, setFilterFace] = useState(''); // '', 'yes', 'no'

  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  // Modal Thêm / Sửa sinh viên
  const [formModal, setFormModal] = useState({ open: false, mode: 'create', studentId: null });
  const [formData, setFormData] = useState({
    mssv: '',
    full_name: '',
    email: '',
    class_id: '',
    status: 'active',
  });
  const [submitting, setSubmitting] = useState(false);

  // Modal Đăng ký / Quản lý khuôn mặt trực tiếp trên trang Quản lý sinh viên
  const [faceModalStudent, setFaceModalStudent] = useState(null);
  const [faceModalLoading, setFaceModalLoading] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [resSt, resCls] = await Promise.all([
        studentService.getStudents({
          search: search.trim() || undefined,
          class_id: filterClassId || undefined,
        }),
        sessionService.getClasses(),
      ]);
      setStudents(resSt.data || []);
      setClasses(resCls.data || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể tải danh sách sinh viên.'));
    } finally {
      setLoading(false);
    }
  }, [search, filterClassId]);

  useEffect(() => {
    const timer = setTimeout(fetchData, 200);
    return () => clearTimeout(timer);
  }, [fetchData]);

  const openCreateModal = () => {
    setError(null);
    setFormData({
      mssv: '',
      full_name: '',
      email: '',
      class_id: classes[0]?.id ? String(classes[0].id) : '',
      status: 'active',
    });
    setFormModal({ open: true, mode: 'create', studentId: null });
  };

  const openEditModal = (st) => {
    setError(null);
    setFormData({
      mssv: st.mssv,
      full_name: st.full_name,
      email: st.email,
      class_id: st.class_id ? String(st.class_id) : '',
      status: st.status || 'active',
    });
    setFormModal({ open: true, mode: 'edit', studentId: st.id });
  };

  const handleSaveStudent = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      if (formModal.mode === 'create') {
        await studentService.createStudent({
          mssv: formData.mssv.trim(),
          full_name: formData.full_name.trim(),
          email: formData.email.trim(),
          class_id: formData.class_id ? Number(formData.class_id) : null,
          status: formData.status,
        });
        setNotice(`Đã thêm sinh viên ${formData.mssv.trim()}.`);
      } else {
        await studentService.updateStudent(formModal.studentId, {
          full_name: formData.full_name.trim(),
          email: formData.email.trim(),
          class_id: formData.class_id ? Number(formData.class_id) : null,
          status: formData.status,
        });
        setNotice(`Đã cập nhật thông tin sinh viên ${formData.mssv}.`);
      }
      setFormModal({ open: false, mode: 'create', studentId: null });
      await fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không lưu được thông tin sinh viên.'));
    } finally {
      setSubmitting(false);
    }
  };

  const openFaceModal = async (studentId) => {
    setFaceModalLoading(true);
    setError(null);
    try {
      const res = await studentService.getStudent(studentId);
      setFaceModalStudent(res.data);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tải được hồ sơ khuôn mặt sinh viên.'));
    } finally {
      setFaceModalLoading(false);
    }
  };

  const refreshFaceModalAndList = async () => {
    if (faceModalStudent?.id) {
      const res = await studentService.getStudent(faceModalStudent.id);
      setFaceModalStudent(res.data);
    }
    await fetchData();
  };

  const handleQuickDeleteFace = async (st) => {
    if (!window.confirm(`Xóa dữ liệu khuôn mặt AI của ${st.full_name} (${st.mssv})?`)) return;
    setError(null);
    try {
      await studentService.deleteFaceProfile(st.id);
      setNotice(`Đã xóa dữ liệu khuôn mặt của ${st.mssv}.`);
      await fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không xóa được dữ liệu khuôn mặt.'));
    }
  };

  const handleToggleStudentStatus = async (st) => {
    const nextStatus = st.status === 'active' ? 'suspended' : 'active';
    const label = nextStatus === 'suspended' ? 'tạm khóa' : 'kích hoạt lại';
    if (!window.confirm(`Bạn muốn ${label} tài khoản sinh viên ${st.mssv}?`)) return;
    try {
      await studentService.updateStudent(st.id, { status: nextStatus });
      setNotice(`Đã ${label} sinh viên ${st.mssv}.`);
      await fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không cập nhật được trạng thái sinh viên.'));
    }
  };

  const filteredStudents = students.filter((st) => {
    if (filterFace === 'yes') return st.has_face_registered;
    if (filterFace === 'no') return !st.has_face_registered;
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Quản Lý Sinh Viên & Dữ Liệu Khuôn Mặt</h2>
          <p className="text-sm text-slate-500 mt-1">
            Quản lý hồ sơ sinh viên, lớp học, trạng thái thẻ RFID và đăng ký/cập nhật/xóa ảnh khuôn mặt YuNet + SFace.
          </p>
        </div>

        {admin && <button
          onClick={openCreateModal}
          className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs flex items-center gap-2 shadow-md shadow-blue-600/20 self-start"
        >
          <UserPlus className="w-4 h-4" />
          Thêm sinh viên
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

      {/* Bộ lọc */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="relative md:col-span-2">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm theo MSSV hoặc họ tên..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <select
          value={filterClassId}
          onChange={(e) => setFilterClassId(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">Tất cả lớp hành chính</option>
          {classes.map((c) => (
            <option key={c.id} value={c.id}>
              {c.class_code} - {c.class_name}
            </option>
          ))}
        </select>

        <select
          value={filterFace}
          onChange={(e) => setFilterFace(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">Tất cả trạng thái khuôn mặt</option>
          <option value="yes">Đã đăng ký khuôn mặt</option>
          <option value="no">Chưa đăng ký khuôn mặt</option>
        </select>
      </div>

      {/* Bảng danh sách */}
      <div className="bg-white rounded-3xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                <th className="py-3.5 px-5">Sinh Viên</th>
                <th className="py-3.5 px-4">Lớp</th>
                <th className="py-3.5 px-4">Thẻ RFID</th>
                <th className="py-3.5 px-4">Khuôn Mặt AI</th>
                <th className="py-3.5 px-4">Trạng Thái</th>
                <th className="py-3.5 px-5 text-right">Thao Tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-slate-400">
                    Đang tải danh sách sinh viên...
                  </td>
                </tr>
              ) : filteredStudents.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-slate-400">
                    Không tìm thấy sinh viên phù hợp.
                  </td>
                </tr>
              ) : (
                filteredStudents.map((st) => (
                  <tr key={st.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3.5 px-5">
                      <div className="font-bold text-slate-800">{st.full_name}</div>
                      <div className="text-[11px] text-slate-500 font-mono">
                        {st.mssv} · <span className="font-sans">{st.email}</span>
                      </div>
                    </td>

                    <td className="py-3.5 px-4">
                      {st.class_code ? (
                        <span className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 font-semibold text-[11px]">
                          {st.class_code}
                        </span>
                      ) : (
                        <span className="text-slate-400 italic">Chưa gán lớp</span>
                      )}
                    </td>

                    <td className="py-3.5 px-4">
                      {st.active_card_uid ? (
                        <div className="inline-flex items-center gap-1.5">
                          <CreditCard className="w-3.5 h-3.5 text-slate-500" />
                          <span className="font-mono font-semibold text-slate-700">{st.active_card_uid}</span>
                          <span
                            className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${
                              st.active_card_status === 'active'
                                ? 'bg-emerald-50 text-emerald-700'
                                : st.active_card_status === 'locked'
                                ? 'bg-amber-50 text-amber-700'
                                : 'bg-rose-50 text-rose-700'
                            }`}
                          >
                            {st.active_card_status}
                          </span>
                        </div>
                      ) : (
                        <span className="text-slate-400">Chưa cấp thẻ</span>
                      )}
                    </td>

                    <td className="py-3.5 px-4">
                      {st.has_face_registered ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold text-[11px]">
                          <ShieldCheck className="w-3.5 h-3.5" />
                          Đã đăng ký ({st.face_reference_count || 1} ảnh)
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200 font-semibold text-[11px]">
                          <ShieldAlert className="w-3.5 h-3.5" />
                          Chưa đăng ký
                        </span>
                      )}
                    </td>

                    <td className="py-3.5 px-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${
                          st.status === 'active'
                            ? 'bg-blue-50 text-blue-700 border-blue-200'
                            : 'bg-rose-50 text-rose-700 border-rose-200'
                        }`}
                      >
                        {st.status === 'active' ? 'Đang học' : st.status === 'suspended' ? 'Tạm khóa' : st.status}
                      </span>
                    </td>

                    <td className="py-3.5 px-5">
                      <div className="flex items-center justify-end gap-1.5">
                        {admin && <><button
                          onClick={() => openFaceModal(st.id)}
                          title={st.has_face_registered ? 'Cập nhật / Xem ảnh khuôn mặt' : 'Đăng ký khuôn mặt'}
                          className={`px-2.5 py-1.5 rounded-lg font-semibold text-[11px] flex items-center gap-1 ${
                            st.has_face_registered
                              ? 'bg-slate-100 hover:bg-blue-50 text-slate-700 hover:text-blue-700'
                              : 'bg-blue-50 hover:bg-blue-100 text-blue-700'
                          }`}
                        >
                          <Camera className="w-3.5 h-3.5" />
                          {st.has_face_registered ? 'Cập nhật mặt' : 'Đăng ký mặt'}
                        </button>

                        {st.has_face_registered && (
                          <button
                            onClick={() => handleQuickDeleteFace(st)}
                            title="Xóa dữ liệu khuôn mặt"
                            className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}

                        <button
                          onClick={() => openEditModal(st)}
                          title="Sửa thông tin sinh viên"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-blue-600 hover:bg-blue-50"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>

                        </>}
                        <Link
                          to={`/students/${st.id}`}
                          title="Xem chi tiết sinh viên & học phần"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50"
                        >
                          <Eye className="w-4 h-4" />
                        </Link>

                        {admin && <button
                          onClick={() => handleToggleStudentStatus(st)}
                          title={st.status === 'active' ? 'Tạm khóa sinh viên' : 'Mở khóa sinh viên'}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-amber-600 hover:bg-amber-50"
                        >
                          {st.status === 'active' ? <Lock className="w-4 h-4" /> : <Unlock className="w-4 h-4" />}
                        </button>}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Thêm / Sửa Sinh Viên */}
      {formModal.open && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl border border-slate-200 shadow-2xl w-full max-w-md p-6 space-y-5">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-slate-800 text-base">
                {formModal.mode === 'create' ? 'Thêm Sinh Viên Mới' : 'Cập Nhật Hồ Sơ Sinh Viên'}
              </h3>
              <button
                onClick={() => setFormModal({ open: false, mode: 'create', studentId: null })}
                className="p-1 text-slate-400 hover:text-slate-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSaveStudent} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">MSSV</label>
                <input
                  type="text"
                  required
                  disabled={formModal.mode === 'edit'}
                  value={formData.mssv}
                  onChange={(e) => setFormData({ ...formData, mssv: e.target.value })}
                  placeholder="VD: SV001 hoặc 22123456"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 disabled:bg-slate-100 disabled:text-slate-500 font-mono"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Họ và Tên</label>
                <input
                  type="text"
                  required
                  value={formData.full_name}
                  onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
                  placeholder="Nguyễn Văn A"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="sv001@student.edu.vn"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Lớp Hành Chính</label>
                  <select
                    value={formData.class_id}
                    onChange={(e) => setFormData({ ...formData, class_id: e.target.value })}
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
                    value={formData.status}
                    onChange={(e) => setFormData({ ...formData, status: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    <option value="active">Đang học (active)</option>
                    <option value="suspended">Tạm khóa (suspended)</option>
                    <option value="graduated">Đã tốt nghiệp</option>
                  </select>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setFormModal({ open: false, mode: 'create', studentId: null })}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-slate-600 font-medium"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold disabled:opacity-50"
                >
                  {submitting ? 'Đang lưu...' : formModal.mode === 'create' ? 'Tạo Sinh Viên' : 'Lưu Thay Đổi'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Đăng Ký / Quản Lý Khuôn Mặt */}
      {(faceModalStudent || faceModalLoading) && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs z-50 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-slate-50 rounded-3xl border border-slate-200 shadow-2xl w-full max-w-3xl p-6 space-y-4 my-8">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-bold text-slate-800 text-base">
                  Quản Lý Khuôn Mặt: {faceModalStudent?.full_name || '...'}{' '}
                  <span className="font-mono text-blue-600">({faceModalStudent?.mssv || '...'})</span>
                </h3>
                <p className="text-xs text-slate-500">
                  Ảnh được kiểm tra độ nét Laplacian (≥40), độ sáng và phát hiện YuNet trước khi trích xuất vector SFace.
                </p>
              </div>
              <button
                onClick={() => setFaceModalStudent(null)}
                className="p-1.5 rounded-xl bg-white border border-slate-200 text-slate-500 hover:text-slate-800"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {faceModalLoading && !faceModalStudent ? (
              <div className="py-12 text-center text-xs text-slate-500">Đang tải hồ sơ sinh trắc học...</div>
            ) : (
              faceModalStudent && (
                <FaceRegistrationPanel
                  student={faceModalStudent}
                  onUpdated={refreshFaceModalAndList}
                />
              )
            )}
          </div>
        </div>
      )}
    </div>
  );
}
