import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Download,
  CalendarDays,
  AlertTriangle,
  Play,
  Square,
  Cpu,
  Filter,
  CreditCard
} from 'lucide-react';
import { reportService } from '../services/reportService';
import { sessionService } from '../services/sessionService';
import { deviceService } from '../services/deviceService';
import { authService } from '../services/authService';
import { extractErrorMessage } from '../utils/errorMapper';

const STATUS_BADGE = {
  present: {
    label: 'Có mặt',
    cls: 'bg-emerald-50 text-emerald-700 border border-emerald-200',
  },
  late: {
    label: 'Đi muộn',
    cls: 'bg-amber-50 text-amber-700 border border-amber-200',
  },
  not_attended: {
    label: 'Chưa điểm danh',
    cls: 'bg-slate-100 text-slate-600 border border-slate-200',
  },
  absent: {
    label: 'Vắng',
    cls: 'bg-rose-50 text-rose-700 border border-rose-200',
  },
  excused: {
    label: 'Có phép',
    cls: 'bg-blue-50 text-blue-700 border border-blue-200',
  },
};

export default function DashboardPage() {
  const isAdmin = authService.getCurrentUser()?.role === "admin";
  const [summary, setSummary] = useState(null);
  const [subjects, setSubjects] = useState([]);
  const [classes, setClasses] = useState([]);
  const [sessions, setSessions] = useState([]);

  // Bộ lọc cho Giảng viên
  const [filterSubject, setFilterSubject] = useState('');
  const [filterClass, setFilterClass] = useState('');
  const [filterDate, setFilterDate] = useState('');
  const [selectedSessionId, setSelectedSessionId] = useState('');

  // Dữ liệu bảng điểm danh buổi học
  const [roster, setRoster] = useState(null);
  const [activeTab, setActiveTab] = useState('all'); // all | present | late | missing
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [loading, setLoading] = useState(true);
  const [togglingSession, setTogglingSession] = useState(false);
  const [pageError, setPageError] = useState(null);
  const [onlineEspCount, setOnlineEspCount] = useState(0);
  const [recentDeviceAlerts, setRecentDeviceAlerts] = useState([]);

  const loadMetaAndSummary = useCallback(async () => {
    try {
      const [resSum, resSubj, resCls, resDevs, resErrLogs] = await Promise.all([
        reportService.getSummary(),
        sessionService.getSubjects(),
        sessionService.getClasses(),
        deviceService.getDevices({ hardware_only: true }),
        isAdmin ? deviceService.getDeviceLogs({ severity: 'error', limit: 3 }) : null,
      ]);
      setSummary(resSum.data);
      setSubjects(resSubj.data);
      setClasses(resCls.data);
      const espOnline = (resDevs.data || []).filter(
        (d) => d.is_actually_online && d.status !== 'disabled'
      ).length;
      setOnlineEspCount(espOnline);
      if (resErrLogs) setRecentDeviceAlerts(resErrLogs.data);
      setPageError(null);
    } catch (err) {
      setPageError(extractErrorMessage(err, 'Không thể tải dữ liệu tổng quan.'));
    }
  }, [isAdmin]);

  const loadSessions = useCallback(async () => {
    try {
      const params = {};
      if (filterSubject) params.subject_id = filterSubject;
      if (filterClass) params.class_id = filterClass;
      if (filterDate) params.session_date = filterDate;

      const res = await sessionService.getSessions(params);
      const list = res.data || [];
      setSessions(list);

      // Giữ nguyên buổi đang chọn nếu còn trong danh sách, hoặc ưu tiên buổi đang active
      setSelectedSessionId((prev) => {
        if (prev && list.some((s) => String(s.id) === String(prev))) {
          return prev;
        }
        const active = list.find((s) => s.status === 'active') || list[0];
        return active ? String(active.id) : '';
      });
    } catch (err) {
      setPageError(extractErrorMessage(err, 'Lỗi lọc danh sách buổi học.'));
    }
  }, [filterSubject, filterClass, filterDate]);

  const loadRoster = useCallback(async (sid) => {
    if (!sid) {
      setRoster(null);
      setLoading(false);
      return;
    }
    try {
      const res = await sessionService.getSessionRoster(sid);
      setRoster(res.data);
    } catch (err) {
      setPageError(extractErrorMessage(err, 'Lỗi tải danh sách sinh viên buổi học.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMetaAndSummary();
  }, [loadMetaAndSummary]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    if (selectedSessionId) {
      loadRoster(selectedSessionId);
    } else {
      setRoster(null);
      setLoading(false);
    }
  }, [selectedSessionId, loadRoster]);

  // Đồng bộ tự động mỗi 5 giây để cập nhật ngay khi ESP32-S3 vừa điểm danh
  useEffect(() => {
    if (!autoRefresh) return;
    const timer = setInterval(() => {
      loadMetaAndSummary();
      if (selectedSessionId) {
        loadRoster(selectedSessionId);
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [autoRefresh, selectedSessionId, loadMetaAndSummary, loadRoster]);

  const handleToggleSessionStatus = async () => {
    if (!roster?.session) return;
    const current = roster.session.status;
    const nextStatus = current === 'active' ? 'closed' : 'active';
    try {
      setTogglingSession(true);
      setPageError(null);
      await sessionService.updateStatus(roster.session.id, nextStatus);
      await Promise.all([loadSessions(), loadRoster(roster.session.id), loadMetaAndSummary()]);
    } catch (err) {
      setPageError(extractErrorMessage(err, 'Không thể đổi trạng thái buổi học.'));
    } finally {
      setTogglingSession(false);
    }
  };

  const handleExportSessionCSV = () => {
    if (!selectedSessionId) return;
    reportService.download(reportService.getSessionExportUrl(selectedSessionId)).catch((err) => setPageError(extractErrorMessage(err, 'Không tải được CSV.')));
  };

  const currentSession = roster?.session;
  const rosterSummary = roster?.summary || {
    total_students: 0,
    on_time_count: 0,
    late_count: 0,
    not_attended_count: 0,
    absent_count: 0,
  };
  const isClosed = currentSession?.status === 'closed';
  const missingCount = isClosed ? rosterSummary.absent_count : rosterSummary.not_attended_count;

  const filteredStudents = (roster?.students || []).filter((st) => {
    if (activeTab === 'all') return true;
    if (activeTab === 'present') return st.attendance_status === 'present';
    if (activeTab === 'late') return st.attendance_status === 'late';
    if (activeTab === 'missing') {
      return st.attendance_status === 'absent' || st.attendance_status === 'not_attended';
    }
    return true;
  });

  if (loading && !summary && !roster) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-500 gap-2">
        <RefreshCw className="w-5 h-5 animate-spin" />
        <span>Đang nạp dữ liệu giảng viên từ cơ sở dữ liệu...</span>
      </div>
    );
  }

  return (
    <div className="space-y-7">
      {/* Header Giảng viên / Tổng quan buổi học */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-blue-600 uppercase tracking-wider">
            Giảng viên / Quản lý điểm danh
          </p>
          <h2 className="text-2xl font-bold text-slate-900 mt-0.5">
            Tổng Quan Điểm Danh Theo Buổi Học
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Theo dõi sinh viên đúng giờ, đi muộn, chưa điểm danh và chốt vắng mặt khi kết thúc buổi học.
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <Link
            to="/devices"
            className={`px-3 py-2 rounded-xl text-xs font-semibold border flex items-center gap-1.5 ${
              onlineEspCount > 0
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-slate-100 text-slate-600 border-slate-200'
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            {onlineEspCount > 0 ? `${onlineEspCount} ESP32 Online` : 'ESP32 Offline'}
          </Link>

          <Link
            to="/rfid-cards"
            className="px-3 py-2 rounded-xl text-xs font-semibold border bg-indigo-50 text-indigo-700 border-indigo-200 hover:bg-indigo-100 flex items-center gap-1.5"
          >
            <CreditCard className="w-3.5 h-3.5" /> Cấp thẻ RFID
          </Link>

          <button
            onClick={() => setAutoRefresh((v) => !v)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold border flex items-center gap-1.5 transition-all ${
              autoRefresh
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-white text-slate-600 border-slate-200'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${autoRefresh ? 'bg-emerald-500 animate-pulse' : 'bg-slate-400'}`} />
            {autoRefresh ? 'Tự động đồng bộ IoT (5s)' : 'Đồng bộ thủ công'}
          </button>

          <button
            onClick={() => {
              loadMetaAndSummary();
              loadSessions();
              if (selectedSessionId) loadRoster(selectedSessionId);
            }}
            className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 font-medium text-xs flex items-center gap-1.5 shadow-sm"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Làm mới
          </button>
        </div>
      </div>

      {pageError && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{pageError}</span>
          </div>
          <button onClick={() => setPageError(null)} className="font-bold">✕</button>
        </div>
      )}

      {recentDeviceAlerts.length > 0 && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
            <span>
              Cảnh báo thiết bị mới nhất ({recentDeviceAlerts[0].device_code}): <b>{recentDeviceAlerts[0].event_type}</b> — {recentDeviceAlerts[0].message}
            </span>
          </div>
          <Link to="/devices" className="font-semibold underline hover:text-amber-900">
            Xem nhật ký thiết bị &rarr;
          </Link>
        </div>
      )}

      {/* Bộ lọc Môn học • Lớp • Ngày • Buổi học */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm">
        <div className="flex items-center gap-2 text-xs font-bold text-slate-700 mb-3">
          <Filter className="w-4 h-4 text-blue-600" />
          <span>Bộ lọc buổi học</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Môn học</label>
            <select
              value={filterSubject}
              onChange={(e) => setFilterSubject(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">-- Tất cả môn học --</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  [{s.subject_code}] {s.subject_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Lớp sinh hoạt</label>
            <select
              value={filterClass}
              onChange={(e) => setFilterClass(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">-- Tất cả lớp --</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.class_code} - {c.class_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Ngày học</label>
            <input
              type="date"
              value={filterDate}
              onChange={(e) => setFilterDate(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Chọn Buổi học</label>
            <select
              value={selectedSessionId}
              onChange={(e) => setSelectedSessionId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 font-semibold focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {sessions.length === 0 && <option value="">Không có buổi học phù hợp</option>}
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  [{s.session_code}] {s.subject_name} ({s.status === 'active' ? 'ĐANG MỞ' : s.status === 'closed' ? 'ĐÃ ĐÓNG' : 'CHỜ MỞ'})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Thông tin buổi học đang xem + Nút Mở/Đóng buổi */}
      {currentSession && (
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-mono font-bold px-2.5 py-0.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200">
                {currentSession.session_code}
              </span>
              {currentSession.course_code && (
                <span className="text-xs font-mono font-semibold px-2.5 py-0.5 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200">
                  Học phần: {currentSession.course_code}
                </span>
              )}
              <span
                className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full uppercase ${
                  currentSession.is_expired
                    ? 'bg-amber-50 text-amber-700 border border-amber-200'
                    : currentSession.status === 'active'
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : currentSession.status === 'closed'
                    ? 'bg-slate-100 text-slate-700 border border-slate-200'
                    : 'bg-amber-50 text-amber-700 border border-amber-200'
                }`}
              >
                {currentSession.is_expired
                  ? 'Đã quá giờ điểm danh (Chờ đóng)'
                  : currentSession.status === 'active'
                  ? 'Đang mở điểm danh'
                  : currentSession.status === 'closed'
                  ? 'Đã kết thúc'
                  : 'Chưa mở'}
              </span>
            </div>

            <h3 className="text-lg font-bold text-slate-900">
              {currentSession.subject_name}
              {currentSession.class_name ? ` — ${currentSession.class_name}` : ''}
            </h3>
            <p className="text-xs text-slate-500 flex flex-wrap items-center gap-x-4 gap-y-1">
              <span>
                <CalendarDays className="w-3.5 h-3.5 inline mr-1 text-slate-400" />
                Ngày học: {new Date(currentSession.start_time).toLocaleDateString('vi-VN')} (
                {new Date(currentSession.start_time).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
                {' - '}
                {new Date(currentSession.end_time).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })})
              </span>
              <span>Đi muộn sau: {currentSession.late_after_minutes} phút</span>
              {currentSession.device_code && (
                <span className="inline-flex items-center gap-1 text-blue-700 font-medium">
                  <Cpu className="w-3.5 h-3.5" /> Thiết bị: {currentSession.device_code}
                </span>
              )}
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              onClick={handleToggleSessionStatus}
              disabled={togglingSession}
              className={`px-4 py-2.5 rounded-xl text-xs font-bold flex items-center gap-1.5 shadow-sm transition-all ${
                currentSession.status === 'active'
                  ? 'bg-rose-600 hover:bg-rose-500 text-white'
                  : 'bg-emerald-600 hover:bg-emerald-500 text-white'
              }`}
            >
              {currentSession.status === 'active' ? (
                <>
                  <Square className="w-3.5 h-3.5" /> Đóng Buổi & Chốt Vắng
                </>
              ) : (
                <>
                  <Play className="w-3.5 h-3.5" /> Mở Lại Điểm Danh
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* 4 Thẻ Thống Kê Buổi Học: Tổng SV • Đúng giờ • Vắng/Chưa điểm danh • Đi muộn */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-sm">
          <p className="text-xs font-semibold text-slate-500">Tổng sinh viên</p>
          <p className="text-3xl font-extrabold text-slate-900 mt-2">{rosterSummary.total_students}</p>
          <p className="text-[11px] text-slate-400 mt-1">Đăng ký học phần</p>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-emerald-200/80 shadow-sm">
          <p className="text-xs font-semibold text-emerald-700">Đúng giờ</p>
          <p className="text-3xl font-extrabold text-emerald-600 mt-2">{rosterSummary.on_time_count}</p>
          <p className="text-[11px] text-emerald-600/70 mt-1">Đã xác minh hợp lệ</p>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-amber-200/80 shadow-sm">
          <p className="text-xs font-semibold text-amber-700">Đi muộn</p>
          <p className="text-3xl font-extrabold text-amber-600 mt-2">{rosterSummary.late_count}</p>
          <p className="text-[11px] text-amber-600/70 mt-1">Sau ngưỡng {currentSession?.late_after_minutes || 15} phút</p>
        </div>

        <div className={`bg-white rounded-2xl p-5 border shadow-sm ${isClosed ? 'border-rose-200/80' : 'border-slate-200/80'}`}>
          <p className={`text-xs font-semibold ${isClosed ? 'text-rose-700' : 'text-slate-600'}`}>
            {isClosed ? 'Vắng mặt' : 'Chưa điểm danh'}
          </p>
          <p className={`text-3xl font-extrabold mt-2 ${isClosed ? 'text-rose-600' : 'text-slate-700'}`}>
            {missingCount}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            {isClosed ? 'Đã chốt vắng sau kết thúc' : 'Chỉ chốt vắng khi đóng buổi'}
          </p>
        </div>
      </div>

      {/* Bảng Danh sách sinh viên theo buổi học */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="font-bold text-slate-800 text-sm mr-2">Danh sách sinh viên</h3>
            {[
              { key: 'all', label: `Tất cả (${rosterSummary.total_students})` },
              { key: 'present', label: `Có mặt (${rosterSummary.on_time_count})` },
              { key: 'late', label: `Muộn (${rosterSummary.late_count})` },
              { key: 'missing', label: `${isClosed ? 'Vắng' : 'Chưa điểm danh'} (${missingCount})` },
            ].map((tab) => (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all ${
                  activeTab === tab.key
                    ? 'bg-slate-900 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <button
            onClick={handleExportSessionCSV}
            disabled={!selectedSessionId}
            className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-40 self-start sm:self-auto"
          >
            <Download className="w-3.5 h-3.5" /> Xuất CSV
          </button>
        </div>

        <div className="divide-y divide-slate-100">
          {filteredStudents.length > 0 ? (
            filteredStudents.map((st) => {
              const badge = STATUS_BADGE[st.attendance_status] || STATUS_BADGE.not_attended;
              const initial = (st.full_name || st.mssv || '?').trim().split(' ').pop().charAt(0).toUpperCase();
              const timeDisplay = st.attendance_time
                ? new Date(st.attendance_time).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
                : 'Chưa điểm danh';

              return (
                <div key={st.student_id} className="px-5 py-3.5 flex items-center justify-between hover:bg-slate-50/70 transition-colors">
                  <div className="flex items-center gap-3.5">
                    <div className="w-10 h-10 rounded-full bg-blue-50 border border-blue-100 text-blue-700 font-bold text-sm flex items-center justify-center shrink-0">
                      {initial}
                    </div>
                    <div>
                      <div className="font-bold text-slate-800 text-sm">{st.full_name}</div>
                      <div className="text-xs text-slate-500 font-mono flex items-center gap-2 mt-0.5">
                        <span>{st.mssv}</span>
                        <span>·</span>
                        <span>{timeDisplay}</span>
                        {st.device_code && (
                          <>
                            <span>·</span>
                            <span className="text-blue-600 font-semibold">{st.device_code}</span>
                          </>
                        )}
                        {!st.has_face_registered && (
                          <span className="text-amber-600 font-sans text-[11px] font-medium">
                            (Chưa đăng ký khuôn mặt)
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <span className={`px-3 py-1 rounded-full text-xs font-bold ${badge.cls}`}>
                    {badge.label}
                  </span>
                </div>
              );
            })
          ) : (
            <div className="py-10 text-center text-slate-400 text-xs">
              {selectedSessionId
                ? 'Không có sinh viên nào thuộc nhóm lọc này.'
                : 'Hãy chọn hoặc tạo buổi học để xem danh sách điểm danh.'}
            </div>
          )}
        </div>
      </div>

      {/* Nhật ký xác minh AI & Thiết bị IoT gần đây */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="w-5 h-5 text-blue-600" />
            <h3 className="font-bold text-slate-800 text-sm">Nhật Ký Xác Minh AI & ESP32 Gần Đây</h3>
          </div>
          <div className="text-xs text-slate-500 flex items-center gap-4">
            <span>Tổng SV hệ thống: <b>{summary?.total_students || 0}</b></span>
            <span>Thời gian AI TB: <b>{summary?.average_processing_time_ms || 0} ms</b></span>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 font-semibold uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3 px-4">Thời gian</th>
                <th className="py-3 px-4">MSSV</th>
                <th className="py-3 px-4">Họ và Tên</th>
                <th className="py-3 px-4">Kết quả</th>
                <th className="py-3 px-4">Độ tương đồng</th>
                <th className="py-3 px-4">Độ trễ</th>
                <th className="py-3 px-4">Chi tiết</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {summary?.recent_verifications?.length > 0 ? (
                summary.recent_verifications.map((log) => {
                  const isMatch = log.result_code === 'MATCH';
                  return (
                    <tr key={log.id} className="hover:bg-slate-50/70">
                      <td className="py-3 px-4 text-slate-500 font-mono">{log.created_at}</td>
                      <td className="py-3 px-4 font-mono font-bold text-slate-800">{log.mssv}</td>
                      <td className="py-3 px-4 font-medium">{log.student_name}</td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] ${
                          isMatch ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
                        }`}>
                          {isMatch ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                          {log.result_code}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-mono font-semibold text-blue-600">
                        {log.verification_score !== null ? log.verification_score.toFixed(4) : '-'}
                      </td>
                      <td className="py-3 px-4 font-mono">{log.processing_time_ms} ms</td>
                      <td className="py-3 px-4 text-slate-500 max-w-xs truncate">
                        {log.failure_reason || 'Xác minh thành công'}
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan="7" className="text-center py-8 text-slate-400">
                    Chưa có nhật ký xác minh nào được ghi nhận.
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
