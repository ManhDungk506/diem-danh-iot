import React, { useState, useEffect } from 'react';
import { Download, Filter, RefreshCw, CheckCircle2 } from 'lucide-react';
import AttendancePhoto from '../components/AttendancePhoto';
import { attendanceService } from '../services/attendanceService';
import { sessionService } from '../services/sessionService';
import { reportService } from '../services/reportService';

export default function ReportsPage() {
  const [records, setRecords] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [selectedSession, setSelectedSession] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchFilters = async () => {
    try {
      const res = await sessionService.getSessions();
      setSessions(res.data);
    } catch (err) {
      console.error('Lỗi tải danh sách buổi học:', err);
    }
  };

  const fetchRecords = async () => {
    try {
      setLoading(true);
      const res = await attendanceService.getRecords({
        session_id: selectedSession || undefined,
        limit: 200
      });
      setRecords(res.data);
    } catch (err) {
      console.error('Lỗi tải lịch sử điểm danh:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchFilters();
  }, []);

  useEffect(() => {
    fetchRecords();
  }, [selectedSession]);

  const handleExportCSV = () => {
    const url = reportService.getExportUrl(selectedSession);
    window.open(url, '_blank');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Lịch Sử Điểm Danh & Báo Cáo</h2>
          <p className="text-sm text-slate-500 mt-1">
            Tra cứu kết quả điểm danh, độ tin cậy AI và trích xuất báo cáo Excel (CSV).
          </p>
        </div>
        <button
          onClick={handleExportCSV}
          className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs flex items-center gap-2 shadow-md shadow-emerald-600/20 self-start transition-all"
        >
          <Download className="w-4 h-4" /> Xuất File CSV (Excel)
        </button>
      </div>

      {/* Bộ lọc */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Filter className="w-4 h-4 text-slate-400" />
          <span className="text-xs font-semibold text-slate-700">Lọc theo buổi học:</span>
          <select
            value={selectedSession}
            onChange={(e) => setSelectedSession(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">-- Tất cả các buổi học --</option>
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>[{s.session_code}] {s.subject_name}</option>
            ))}
          </select>
        </div>

        <button
          onClick={fetchRecords}
          className="text-xs text-blue-600 hover:text-blue-700 font-semibold flex items-center gap-1"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Làm mới dữ liệu
        </button>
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
                <th className="py-3.5 px-4 text-center whitespace-nowrap">Ảnh điểm danh</th>
                <th className="py-3.5 px-4">Phương thức</th>
                <th className="py-3.5 px-4">Độ tương đồng AI</th>
                <th className="py-3.5 px-4">Mã thiết bị</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {loading ? (
                <tr>
                  <td colSpan="8" className="text-center py-10 text-slate-400">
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
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] bg-emerald-50 text-emerald-700 border border-emerald-200">
                        <CheckCircle2 className="w-3 h-3" /> Có mặt
                      </span>
                    </td>
                    <td className="py-2 px-4 text-center">
                      <AttendancePhoto recordId={r.has_photo && r.id} name={r.student_name} mssv={r.mssv} time={r.attendance_time}/>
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
                  <td colSpan="8" className="text-center py-10 text-slate-400">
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
