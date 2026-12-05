import React, { useState, useEffect, useCallback } from 'react';
import { Download, Filter, RefreshCw, CheckCircle2, Clock } from 'lucide-react';
import { attendanceService } from '../services/attendanceService';
import { sessionService } from '../services/sessionService';
import { reportService } from '../services/reportService';

export default function ReportsPage() {
  const [records, setRecords] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [classes, setClasses] = useState([]);

  const [selectedSubject, setSelectedSubject] = useState('');
  const [selectedClass, setSelectedClass] = useState('');
  const [selectedDate, setSelectedDate] = useState('');
  const [selectedSession, setSelectedSession] = useState('');
  const [selectedStatus, setSelectedStatus] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchFilters = async () => {
    try {
      const [resSes, resSub, resCls] = await Promise.all([
        sessionService.getSessions(),
        sessionService.getSubjects(),
        sessionService.getClasses(),
      ]);
      setSessions(resSes.data);
      setSubjects(resSub.data);
      setClasses(resCls.data);
    } catch (err) {
      console.error('Lỗi tải danh mục lọc:', err);
    }
  };

  const fetchRecords = useCallback(async () => {
    try {
      setLoading(true);
      const res = await attendanceService.getRecords({
        session_id: selectedSession || undefined,
        subject_id: selectedSubject || undefined,
        class_id: selectedClass || undefined,
        attendance_date: selectedDate || undefined,
        status: selectedStatus || undefined,
        limit: 200,
      });
      setRecords(res.data);
    } catch (err) {
      console.error('Lỗi tải lịch sử điểm danh:', err);
    } finally {
      setLoading(false);
    }
  }, [selectedSession, selectedSubject, selectedClass, selectedDate, selectedStatus]);

  useEffect(() => {
    fetchFilters();
  }, []);

  useEffect(() => {
    fetchRecords();
  }, [fetchRecords]);

  const handleExportCSV = () => {
    const url = reportService.getExportUrl({
      session_id: selectedSession,
      subject_id: selectedSubject,
      class_id: selectedClass,
      attendance_date: selectedDate,
    });
    window.open(url, '_blank');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Lịch Sử Điểm Danh & Báo Cáo</h2>
          <p className="text-sm text-slate-500 mt-1">
            Lọc theo môn học, lớp, ngày học, buổi học và xuất báo cáo CSV (Excel).
          </p>
        </div>
        <button
          onClick={handleExportCSV}
          className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs flex items-center gap-2 shadow-md shadow-emerald-600/20 self-start transition-all"
        >
          <Download className="w-4 h-4" /> Xuất File CSV (Excel)
        </button>
      </div>

      {/* Bộ lọc đa tiêu chí */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-700">
            <Filter className="w-4 h-4 text-blue-600" />
            <span>Bộ lọc lịch sử điểm danh</span>
          </div>
          <button
            onClick={fetchRecords}
            className="text-xs text-blue-600 hover:text-blue-700 font-semibold flex items-center gap-1"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Làm mới dữ liệu
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
          <select
            value={selectedSubject}
            onChange={(e) => setSelectedSubject(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700"
          >
            <option value="">-- Tất cả môn học --</option>
            {subjects.map((s) => <option key={s.id} value={s.id}>{s.subject_code} - {s.subject_name}</option>)}
          </select>

          <select
            value={selectedClass}
            onChange={(e) => setSelectedClass(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700"
          >
            <option value="">-- Tất cả lớp --</option>
            {classes.map((c) => <option key={c.id} value={c.id}>{c.class_code} - {c.class_name}</option>)}
          </select>

          <input
            type="date"
            value={selectedDate}
            onChange={(e) => setSelectedDate(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700"
          />

          <select
            value={selectedSession}
            onChange={(e) => setSelectedSession(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700"
          >
            <option value="">-- Tất cả buổi học --</option>
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>[{s.session_code}] {s.subject_name}</option>
            ))}
          </select>

          <select
            value={selectedStatus}
            onChange={(e) => setSelectedStatus(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700"
          >
            <option value="">-- Mọi trạng thái --</option>
            <option value="present">Đúng giờ (Có mặt)</option>
            <option value="late">Đi muộn</option>
          </select>
        </div>
      </div>

      {/* Bảng kết quả điểm danh */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 font-semibold uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3.5 px-4">Thời gian</th>
                <th className="py-3.5 px-4">MSSV</th>
                <th className="py-3.5 px-4">Họ và Tên</th>
                <th className="py-3.5 px-4">Trạng thái</th>
                <th className="py-3.5 px-4">Phương thức</th>
                <th className="py-3.5 px-4">Độ tương đồng AI</th>
                <th className="py-3.5 px-4">Mã thiết bị</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {loading ? (
                <tr>
                  <td colSpan="7" className="text-center py-10 text-slate-400">
                    Đang tải dữ liệu điểm danh...
                  </td>
                </tr>
              ) : records.length > 0 ? (
                records.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3.5 px-4 text-slate-500 font-mono">
                      {new Date(r.attendance_time).toLocaleString('vi-VN')}
                    </td>
                    <td className="py-3.5 px-4 font-mono font-bold text-slate-900">{r.mssv}</td>
                    <td className="py-3.5 px-4 font-semibold text-slate-800">{r.student_name}</td>
                    <td className="py-3.5 px-4">
                      {r.status === 'late' ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] bg-amber-50 text-amber-700 border border-amber-200">
                          <Clock className="w-3 h-3" /> Đi muộn
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] bg-emerald-50 text-emerald-700 border border-emerald-200">
                          <CheckCircle2 className="w-3 h-3" /> Có mặt
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px] text-slate-600">
                      {r.verification_method}
                    </td>
                    <td className="py-3.5 px-4 font-mono font-bold text-blue-600">
                      {r.verification_score !== null ? r.verification_score.toFixed(4) : 'N/A'}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-slate-500">
                      {r.device_code || 'DEV_WEBCAM_01'}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="7" className="text-center py-10 text-slate-400">
                    Chưa có bản ghi điểm danh nào trong phạm vi tra cứu.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
