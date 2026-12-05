import React, { useState, useEffect } from 'react';
import { CalendarDays, Plus, Play, Square, Clock, CheckCircle2, AlertCircle, RefreshCw } from 'lucide-react';
import { sessionService } from '../services/sessionService';

export default function SessionsPage() {
  const [sessions, setSessions] = useState([]);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);

  // Modal tạo buổi học
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [sessionCode, setSessionCode] = useState('');
  const [classId, setClassId] = useState('');
  const [subjectId, setSubjectId] = useState('');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const fetchSessions = async () => {
    try {
      setLoading(true);
      const [resSessions, resClasses, resSubjects] = await Promise.all([
        sessionService.getSessions(),
        sessionService.getClasses(),
        sessionService.getSubjects()
      ]);
      setSessions(resSessions.data);
      setClasses(resClasses.data);
      setSubjects(resSubjects.data);
    } catch (err) {
      console.error('Lỗi tải danh sách buổi học:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSessions();
  }, []);

  const handleCreateSession = async (e) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await sessionService.createSession({
        session_code: sessionCode.trim(),
        class_id: classId ? parseInt(classId, 10) : null,
        subject_id: parseInt(subjectId, 10),
        lecturer_id: 1, // Default admin/lecturer
        start_time: startTime,
        end_time: endTime,
        status: 'active'
      });
      setIsModalOpen(false);
      setSessionCode('');
      fetchSessions();
    } catch (err) {
      setError(err.response?.data?.detail?.message || err.response?.data?.detail || 'Lỗi tạo buổi học.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleStatus = async (sessionId, currentStatus) => {
    const nextStatus = currentStatus === 'active' ? 'closed' : 'active';
    try {
      await sessionService.updateStatus(sessionId, nextStatus);
      fetchSessions();
    } catch (err) {
      console.error('Lỗi cập nhật trạng thái:', err);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Quản Lý Buổi Học & Điểm Danh</h2>
          <p className="text-sm text-slate-500 mt-1">
            Thiết lập lịch học, mở hoặc đóng cổng điểm danh cho từng lớp và môn học.
          </p>
        </div>
        <button
          onClick={() => {
            const now = new Date();
            const startStr = now.toISOString().slice(0, 16);
            const later = new Date(now.getTime() + 4 * 3600000);
            const endStr = later.toISOString().slice(0, 16);
            setStartTime(startStr);
            setEndTime(endStr);
            setSessionCode(`SES_${Math.floor(Math.random() * 90000 + 10000)}`);
            setIsModalOpen(true);
          }}
          className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center gap-2 shadow-md shadow-blue-600/20 self-start transition-all"
        >
          <Plus className="w-4 h-4" /> Tạo Buổi Học Mới
        </button>
      </div>

      {/* Danh sách buổi học */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {loading ? (
          <div className="col-span-full py-16 text-center text-slate-400">Đang nạp buổi học...</div>
        ) : sessions.length > 0 ? (
          sessions.map((s) => {
            const isActive = s.status === 'active';
            return (
              <div key={s.id} className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4 hover:border-slate-300 transition-all">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="font-mono text-xs font-bold text-blue-600">{s.session_code}</span>
                    <h3 className="font-bold text-base text-slate-800 mt-1">{s.subject_name || 'Môn học'}</h3>
                    <p className="text-xs text-slate-500">{s.class_name || 'Lớp mở rộng'}</p>
                  </div>
                  <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                    isActive ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-600 border border-slate-200'
                  }`}>
                    {isActive ? 'ĐANG MỞ' : 'ĐÃ ĐÓNG'}
                  </span>
                </div>

                <div className="space-y-1.5 text-xs text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-100">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Giảng viên:</span>
                    <span className="font-medium text-slate-700">{s.lecturer_name || 'N/A'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Thời gian:</span>
                    <span className="font-medium text-slate-700 font-mono text-[11px]">
                      {new Date(s.start_time).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })} - {new Date(s.end_time).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Đã điểm danh:</span>
                    <span className="font-bold text-emerald-600">{s.attended_count} sinh viên</span>
                  </div>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    onClick={() => handleToggleStatus(s.id, s.status)}
                    className={`flex-1 py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition-all ${
                      isActive 
                        ? 'bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200' 
                        : 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200'
                    }`}
                  >
                    {isActive ? (
                      <>
                        <Square className="w-3.5 h-3.5" /> Đóng Điểm Danh
                      </>
                    ) : (
                      <>
                        <Play className="w-3.5 h-3.5" /> Mở Điểm Danh
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })
        ) : (
          <div className="col-span-full py-16 text-center text-slate-400">
            Chưa có buổi học nào được tạo.
          </div>
        )}
      </div>

      {/* Modal Tạo Buổi Học */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 shadow-2xl border border-slate-100">
            <h3 className="text-lg font-bold text-slate-800 mb-1">Thiết Lập Buổi Học Mới</h3>
            <p className="text-xs text-slate-500 mb-4">Mở buổi điểm danh và liên kết môn học, lớp học.</p>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-rose-50 text-rose-700 border border-rose-200 text-xs">
                {error}
              </div>
            )}

            <form onSubmit={handleCreateSession} className="space-y-3.5 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Mã buổi học *</label>
                <input
                  type="text"
                  required
                  value={sessionCode}
                  onChange={(e) => setSessionCode(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 font-mono text-xs focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Môn học *</label>
                <select
                  required
                  value={subjectId}
                  onChange={(e) => setSubjectId(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white"
                >
                  <option value="">-- Chọn môn học --</option>
                  {subjects.map((sub) => (
                    <option key={sub.id} value={sub.id}>{sub.subject_code} - {sub.subject_name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Lớp sinh hoạt / Học phần</label>
                <select
                  value={classId}
                  onChange={(e) => setClassId(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white"
                >
                  <option value="">-- Chọn lớp học --</option>
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>{c.class_code} - {c.class_name}</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Bắt đầu *</label>
                  <input
                    type="datetime-local"
                    required
                    value={startTime}
                    onChange={(e) => setStartTime(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Kết thúc *</label>
                  <input
                    type="datetime-local"
                    required
                    value={endTime}
                    onChange={(e) => setEndTime(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium shadow-md shadow-blue-600/30"
                >
                  {submitting ? 'Đang tạo...' : 'Lưu & Mở Điểm Danh'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
