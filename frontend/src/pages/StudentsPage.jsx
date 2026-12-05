import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { 
  Users, 
  Search, 
  Plus, 
  CheckCircle2, 
  AlertCircle, 
  Eye, 
  Camera, 
  Trash2, 
  RefreshCw 
} from 'lucide-react';
import { studentService } from '../services/studentService';
import { sessionService } from '../services/sessionService';

export default function StudentsPage() {
  const [students, setStudents] = useState([]);
  const [classes, setClasses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [selectedClass, setSelectedClass] = useState('');

  // Modal tạo mới sinh viên
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [newMssv, setNewMssv] = useState('');
  const [newFullName, setNewFullName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newClassId, setNewClassId] = useState('');
  const [modalError, setModalError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [resStudents, resClasses] = await Promise.all([
        studentService.getStudents({ search, class_id: selectedClass || undefined }),
        sessionService.getClasses()
      ]);
      setStudents(resStudents.data);
      setClasses(resClasses.data);
    } catch (err) {
      console.error('Lỗi nạp danh sách sinh viên:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [search, selectedClass]);

  const handleCreateStudent = async (e) => {
    e.preventDefault();
    setModalError(null);
    setSubmitting(true);
    try {
      await studentService.createStudent({
        mssv: newMssv.trim(),
        full_name: newFullName.trim(),
        email: newEmail.trim(),
        class_id: newClassId ? parseInt(newClassId, 10) : null,
        status: 'active'
      });
      setIsAddModalOpen(false);
      setNewMssv('');
      setNewFullName('');
      setNewEmail('');
      setNewClassId('');
      fetchData();
    } catch (err) {
      setModalError(err.response?.data?.detail?.message || err.response?.data?.detail || 'Lỗi tạo sinh viên.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Quản Lý Danh Sách Sinh Viên</h2>
          <p className="text-sm text-slate-500 mt-1">
            Tra cứu thông tin, đăng ký hồ sơ khuôn mặt AI và quản lý liên kết lớp học.
          </p>
        </div>
        <button
          onClick={() => setIsAddModalOpen(true)}
          className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center gap-2 shadow-md shadow-blue-600/20 self-start transition-all"
        >
          <Plus className="w-4 h-4" /> Thêm Sinh Viên Mới
        </button>
      </div>

      {/* Bộ lọc và Tìm kiếm */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm flex flex-col md:flex-row items-center gap-3">
        <div className="relative flex-1 w-full">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Tìm theo MSSV hoặc họ tên sinh viên..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <div className="flex items-center gap-2 w-full md:w-auto">
          <select
            value={selectedClass}
            onChange={(e) => setSelectedClass(e.target.value)}
            className="w-full md:w-auto px-3.5 py-2 rounded-xl border border-slate-200 text-xs bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">-- Tất cả lớp học --</option>
            {classes.map((c) => (
              <option key={c.id} value={c.id}>{c.class_code} - {c.class_name}</option>
            ))}
          </select>
          <button
            onClick={fetchData}
            title="Làm mới danh sách"
            className="p-2 rounded-xl border border-slate-200 text-slate-500 hover:bg-slate-50"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Bảng danh sách sinh viên */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 font-semibold uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3.5 px-4">MSSV</th>
                <th className="py-3.5 px-4">Họ và Tên</th>
                <th className="py-3.5 px-4">Email</th>
                <th className="py-3.5 px-4">Lớp Sinh Hoạt</th>
                <th className="py-3.5 px-4">Khuôn mặt AI</th>
                <th className="py-3.5 px-4">Trạng thái</th>
                <th className="py-3.5 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {loading ? (
                <tr>
                  <td colSpan="7" className="text-center py-10 text-slate-400">
                    Đang nạp danh sách sinh viên...
                  </td>
                </tr>
              ) : students.length > 0 ? (
                students.map((st) => (
                  <tr key={st.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3.5 px-4 font-mono font-bold text-slate-900">{st.mssv}</td>
                    <td className="py-3.5 px-4 font-semibold text-slate-800">{st.full_name}</td>
                    <td className="py-3.5 px-4 text-slate-500">{st.email}</td>
                    <td className="py-3.5 px-4">
                      {st.class_code ? (
                        <span className="px-2 py-0.5 rounded-md bg-slate-100 border border-slate-200 font-medium text-[11px]">
                          {st.class_code}
                        </span>
                      ) : (
                        <span className="text-slate-400 italic">Chưa xếp lớp</span>
                      )}
                    </td>
                    <td className="py-3.5 px-4">
                      {st.has_face_registered ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] bg-emerald-50 text-emerald-700 border border-emerald-200">
                          <CheckCircle2 className="w-3 h-3" /> Đã đăng ký
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] bg-amber-50 text-amber-700 border border-amber-200">
                          <AlertCircle className="w-3 h-3" /> Chưa đăng ký
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className="capitalize font-medium text-[11px] text-slate-600">
                        {st.status === 'active' ? 'Hoạt động' : 'Tạm khóa'}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <Link
                        to={`/students/${st.id}`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-blue-50 text-blue-700 hover:bg-blue-100 font-semibold text-xs border border-blue-200 transition-colors"
                      >
                        <Camera className="w-3.5 h-3.5" />
                        {st.has_face_registered ? 'Xem / Đổi Ảnh' : 'Đăng Ký Ảnh AI'}
                      </Link>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="7" className="text-center py-10 text-slate-400">
                    Không tìm thấy sinh viên nào phù hợp với điều kiện tìm kiếm.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Thêm Sinh Viên */}
      {isAddModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 shadow-2xl border border-slate-100">
            <h3 className="text-lg font-bold text-slate-800 mb-1">Thêm Sinh Viên Mới</h3>
            <p className="text-xs text-slate-500 mb-4">Điền đầy đủ thông tin để cấp hồ sơ sinh viên.</p>

            {modalError && (
              <div className="mb-4 p-3 rounded-xl bg-rose-50 text-rose-700 border border-rose-200 text-xs">
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateStudent} className="space-y-3.5 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Mã số sinh viên (MSSV) *</label>
                <input
                  type="text"
                  required
                  placeholder="Ví dụ: 22123470"
                  value={newMssv}
                  onChange={(e) => setNewMssv(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Họ và Tên *</label>
                <input
                  type="text"
                  required
                  placeholder="Ví dụ: Nguyễn Văn Hoàng"
                  value={newFullName}
                  onChange={(e) => setNewFullName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Email sinh viên *</label>
                <input
                  type="email"
                  required
                  placeholder="hoang.nv@st.university.edu.vn"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Lớp sinh hoạt</label>
                <select
                  value={newClassId}
                  onChange={(e) => setNewClassId(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
                >
                  <option value="">-- Chọn lớp học --</option>
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>{c.class_code} - {c.class_name}</option>
                  ))}
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsAddModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50 font-medium"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium shadow-md shadow-blue-600/30 disabled:opacity-50"
                >
                  {submitting ? 'Đang tạo...' : 'Lưu Sinh Viên'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
