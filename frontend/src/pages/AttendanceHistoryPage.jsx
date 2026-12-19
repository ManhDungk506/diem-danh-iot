import React, { useState, useEffect, useCallback } from 'react';
import {
  History,
  Search,
  Download,
  RefreshCw,
  CheckCircle2,
  Clock,
  ShieldAlert,
  AlertCircle,
  Eye,
  X,
} from 'lucide-react';
import { attendanceService } from '../services/attendanceService';
import { sessionService } from '../services/sessionService';
import { reportService } from '../services/reportService';
import AiPipelineInspector from '../components/AiPipelineInspector';
import { extractErrorMessage } from '../utils/errorMapper';

import { buildInspectorDataFromLog } from '../utils/aiInspectorData';

export default function AttendanceHistoryPage() {
  const [activeTab, setActiveTab] = useState('records'); // 'records' | 'logs'
  const [records, setRecords] = useState([]);
  const [logs, setLogs] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [classes, setClasses] = useState([]);
  const [selectedInspector, setSelectedInspector] = useState(null); // { title, item, siblings }

  const [filters, setFilters] = useState({
    session_id: '',
    subject_id: '',
    class_id: '',
    attendance_date: '',
    status: '',
    search: '',
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchMetadata = useCallback(async () => {
    try {
      const [resSes, resSubj, resCls] = await Promise.all([
        sessionService.getSessions(),
        sessionService.getSubjects(),
        sessionService.getClasses(),
      ]);
      setSessions(resSes.data || []);
      setSubjects(resSubj.data || []);
      setClasses(resCls.data || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tải được dữ liệu bộ lọc.'));
    }
  }, []);

  const fetchHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {};
      if (filters.session_id) params.session_id = filters.session_id;
      if (filters.subject_id) params.subject_id = filters.subject_id;
      if (filters.class_id) params.class_id = filters.class_id;
      if (filters.attendance_date) params.attendance_date = filters.attendance_date;
      if (filters.status) params.status = filters.status;

      const [resRec, resLogs] = await Promise.all([
        attendanceService.getRecords(params),
        attendanceService.getLogs({
          session_id: filters.session_id || undefined,
          limit: 200,
        }),
      ]);
      setRecords(resRec.data || []);
      setLogs(resLogs.data || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tải được lịch sử điểm danh.'));
    } finally {
      setLoading(false);
    }
  }, [
    filters.session_id,
    filters.subject_id,
    filters.class_id,
    filters.attendance_date,
    filters.status,
  ]);

  useEffect(() => {
    fetchMetadata();
  }, [fetchMetadata]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const openLogInspector = (log) => {
    const txId = log.transaction_id;
    const siblings = txId
      ? logs
          .filter((x) => x.transaction_id === txId)
          .sort((a, b) => (a.attempt_number || 1) - (b.attempt_number || 1))
      : [log];
    setSelectedInspector({
      activeLog: log,
      siblings,
      inspectorData: buildInspectorDataFromLog(log),
    });
  };

  const openRecordInspector = (rec) => {
    const matched = logs.find(
      (l) => l.session_id === rec.session_id && l.student_id === rec.student_id && l.result_code === 'MATCH'
    ) || logs.find((l) => l.session_id === rec.session_id && l.student_id === rec.student_id);
    if (matched) {
      openLogInspector(matched);
      return;
    }
    setSelectedInspector({
      activeLog: null,
      siblings: [],
      inspectorData: {
        mssv: rec.mssv,
        student_name: rec.student_name,
        session_code: rec.session_code,
        device_code: rec.device_code,
        result_code: 'MATCH',
        score: rec.verification_score,
        captured_at: rec.attendance_time,
        pipeline_steps: [],
      },
    });
  };

  const kw = filters.search.trim().toLowerCase();
  const visibleRecords = records.filter((r) => {
    if (!kw) return true;
    return (
      (r.mssv || '').toLowerCase().includes(kw) ||
      (r.student_name || '').toLowerCase().includes(kw) ||
      (r.session_code || '').toLowerCase().includes(kw)
    );
  });

  const visibleLogs = logs.filter((l) => {
    if (!kw) return true;
    return (
      (l.mssv || '').toLowerCase().includes(kw) ||
      (l.student_name || '').toLowerCase().includes(kw) ||
      (l.result_code || '').toLowerCase().includes(kw) ||
      (l.transaction_id || '').toLowerCase().includes(kw)
    );
  });

  const exportUrl = reportService.getExportUrl({
    session_id: filters.session_id,
    subject_id: filters.subject_id,
    class_id: filters.class_id,
    attendance_date: filters.attendance_date,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Lịch Sử Điểm Danh &amp; Nhật Ký Xác Minh AI</h2>
          <p className="text-sm text-slate-500 mt-1">
            Tra cứu bản ghi điểm danh và chi tiết thông số AI (kể cả các lần thất bại hoặc chụp lại theo transaction_id).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchHistory}
            className="px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Làm mới
          </button>
          <a
            href="#"
            onClick={(event) => { event.preventDefault(); reportService.download(exportUrl).catch(() => setError("Không tải được CSV.")); }}
            target="_blank"
            rel="noreferrer"
            className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5 shadow-sm"
          >
            <Download className="w-4 h-4" /> Xuất CSV
          </a>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Bộ lọc */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm grid grid-cols-1 md:grid-cols-6 gap-3 text-xs">
        <div className="relative md:col-span-2">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={filters.search}
            onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            placeholder="Tìm MSSV, họ tên, mã buổi, mã giao dịch TX..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200"
          />
        </div>

        <select
          value={filters.session_id}
          onChange={(e) => setFilters({ ...filters, session_id: e.target.value })}
          className="px-3 py-2 rounded-xl border border-slate-200 bg-white"
        >
          <option value="">Tất cả buổi học</option>
          {sessions.map((s) => (
            <option key={s.id} value={s.id}>
              {s.session_code} ({s.session_date})
            </option>
          ))}
        </select>

        <select
          value={filters.subject_id}
          onChange={(e) => setFilters({ ...filters, subject_id: e.target.value })}
          className="px-3 py-2 rounded-xl border border-slate-200 bg-white"
        >
          <option value="">Tất cả môn học</option>
          {subjects.map((sub) => (
            <option key={sub.id} value={sub.id}>
              {sub.subject_code} - {sub.subject_name}
            </option>
          ))}
        </select>

        <select
          value={filters.class_id}
          onChange={(e) => setFilters({ ...filters, class_id: e.target.value })}
          className="px-3 py-2 rounded-xl border border-slate-200 bg-white"
        >
          <option value="">Tất cả lớp</option>
          {classes.map((c) => (
            <option key={c.id} value={c.id}>
              {c.class_code}
            </option>
          ))}
        </select>

        <input
          type="date"
          value={filters.attendance_date}
          onChange={(e) => setFilters({ ...filters, attendance_date: e.target.value })}
          className="px-3 py-2 rounded-xl border border-slate-200 bg-white"
        />
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-slate-200 pb-2">
        <button
          onClick={() => setActiveTab('records')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 ${
            activeTab === 'records'
              ? 'bg-blue-600 text-white shadow-sm'
              : 'bg-white text-slate-600 border border-slate-200'
          }`}
        >
          <History className="w-3.5 h-3.5" />
          Bản ghi điểm danh ({visibleRecords.length})
        </button>
        <button
          onClick={() => setActiveTab('logs')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 ${
            activeTab === 'logs'
              ? 'bg-blue-600 text-white shadow-sm'
              : 'bg-white text-slate-600 border border-slate-200'
          }`}
        >
          <ShieldAlert className="w-3.5 h-3.5" />
          Nhật ký xác minh AI ({visibleLogs.length})
        </button>
      </div>

      {activeTab === 'records' ? (
        <div className="bg-white rounded-3xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase">
                  <th className="py-3.5 px-5">Sinh Viên</th>
                  <th className="py-3.5 px-4">Buổi Học / Môn</th>
                  <th className="py-3.5 px-4">Thời Gian</th>
                  <th className="py-3.5 px-4">Trạng Thái</th>
                  <th className="py-3.5 px-4">Điểm AI</th>
                  <th className="py-3.5 px-4">Thiết Bị</th>
                  <th className="py-3.5 px-5 text-right">Phân Tích</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {loading ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-slate-400">
                      Đang tải lịch sử...
                    </td>
                  </tr>
                ) : visibleRecords.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-slate-400">
                      Chưa có bản ghi điểm danh phù hợp bộ lọc.
                    </td>
                  </tr>
                ) : (
                  visibleRecords.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50/60">
                      <td className="py-3.5 px-5">
                        <div className="font-bold text-slate-800">{r.student_name || '—'}</div>
                        <div className="text-[11px] font-mono text-slate-500">{r.mssv || '—'}</div>
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-700">{r.session_code || `Buổi #${r.session_id}`}</div>
                        <div className="text-[11px] text-slate-500">
                          {r.subject_name || '—'} {r.class_code ? `· ${r.class_code}` : ''}
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-slate-600">
                        {r.attendance_time ? new Date(r.attendance_time).toLocaleString('vi-VN') : '—'}
                      </td>
                      <td className="py-3.5 px-4">
                        {r.status === 'late' ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-700 border border-amber-200 font-semibold text-[11px]">
                            <Clock className="w-3 h-3" /> Đi muộn
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold text-[11px]">
                            <CheckCircle2 className="w-3 h-3" /> Đúng giờ
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-slate-700">
                        {r.verification_score !== null && r.verification_score !== undefined
                          ? Number(r.verification_score).toFixed(4)
                          : '—'}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-slate-600">
                        {r.device_code || '—'}
                      </td>
                      <td className="py-3.5 px-5 text-right">
                        <button
                          type="button"
                          onClick={() => openRecordInspector(r)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-blue-50 text-slate-700 hover:text-blue-700 font-semibold text-[11px]"
                        >
                          <Eye className="w-3.5 h-3.5" /> Chi tiết AI
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-3xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase">
                  <th className="py-3.5 px-5">Thời Gian</th>
                  <th className="py-3.5 px-4">Sinh Viên</th>
                  <th className="py-3.5 px-4">Giao Dịch (TX / Lần)</th>
                  <th className="py-3.5 px-4">Mã Kết Quả</th>
                  <th className="py-3.5 px-4">Thông Số AI</th>
                  <th className="py-3.5 px-4">Nguyên Nhân</th>
                  <th className="py-3.5 px-5 text-right">Phân Tích</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {visibleLogs.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-slate-400">
                      Chưa có nhật ký xác minh AI.
                    </td>
                  </tr>
                ) : (
                  visibleLogs.map((l) => (
                    <tr key={l.id} className="hover:bg-slate-50/60">
                      <td className="py-3 px-5 text-slate-500 whitespace-nowrap">
                        {l.created_at ? new Date(l.created_at).toLocaleString('vi-VN') : '—'}
                      </td>
                      <td className="py-3 px-4">
                        <div className="font-semibold text-slate-800">{l.student_name || 'Chưa xác định'}</div>
                        <div className="text-[11px] font-mono text-slate-500">{l.mssv || 'N/A'}</div>
                      </td>
                      <td className="py-3 px-4 font-mono text-[11px]">
                        <div className="text-slate-700 font-semibold">
                          Lần {l.attempt_number || 1}/3
                        </div>
                        <div className="text-slate-400 truncate max-w-[140px]" title={l.transaction_id || l.request_id}>
                          {l.transaction_id || l.request_id}
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <span
                          className={`px-2 py-0.5 rounded-full font-mono text-[11px] font-semibold border ${
                            l.result_code === 'MATCH'
                              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                              : l.result_code === 'ALREADY_ATTENDED'
                              ? 'bg-blue-50 text-blue-700 border-blue-200'
                              : 'bg-rose-50 text-rose-700 border-rose-200'
                          }`}
                        >
                          {l.result_code}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-mono text-slate-600 text-[11px]">
                        {l.verification_score != null ? `Cosine ${Number(l.verification_score).toFixed(4)}` : 'Chưa so khớp'}{' '}
                        · {l.processing_time_ms != null ? `${Math.round(l.processing_time_ms)}ms` : '—'}
                        {l.analysis?.blur_score != null && (
                          <span className="block text-[10px] text-slate-400">
                            Nét {Number(l.analysis.blur_score).toFixed(1)} · Sáng {Number(l.analysis.brightness).toFixed(0)} · Mặt {l.analysis.num_faces ?? 0}
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-slate-600 max-w-xs truncate" title={l.failure_reason || ''}>
                        {l.failure_reason || 'Xác minh hợp lệ'}
                      </td>
                      <td className="py-3 px-5 text-right">
                        <button
                          type="button"
                          onClick={() => openLogInspector(l)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-blue-50 text-slate-700 hover:text-blue-700 font-semibold text-[11px]"
                        >
                          <Eye className="w-3.5 h-3.5" /> Chi tiết AI
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Modal Chi tiết Phân tích AI & Liên kết Transaction */}
      {selectedInspector && (
        <div className="fixed inset-0 bg-slate-900/55 backdrop-blur-xs z-50 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-3xl border border-slate-200 shadow-2xl w-full max-w-5xl p-6 space-y-4 my-8 max-h-[92vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="font-bold text-slate-800 text-base">
                  Chi Tiết Phân Tích Xác Minh AI ({selectedInspector.inspectorData?.mssv || 'N/A'})
                </h3>
                <p className="text-xs text-slate-500">
                  Thông số chất lượng ảnh, YuNet, SFace, từng bước pipeline và ảnh thực tế (nếu còn trong thời hạn lưu).
                </p>
              </div>
              <button
                onClick={() => setSelectedInspector(null)}
                className="p-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {selectedInspector.siblings.length > 1 && (
              <div className="flex flex-wrap items-center gap-2 bg-slate-50 p-3 rounded-xl border border-slate-200 text-xs">
                <span className="font-semibold text-slate-600">Các lần chụp cùng giao dịch ({selectedInspector.activeLog?.transaction_id}):</span>
                {selectedInspector.siblings.map((sib) => {
                  const active = selectedInspector.activeLog?.id === sib.id;
                  return (
                    <button
                      key={sib.id}
                      type="button"
                      onClick={() =>
                        setSelectedInspector((prev) => ({
                          ...prev,
                          activeLog: sib,
                          inspectorData: buildInspectorDataFromLog(sib),
                        }))
                      }
                      className={`px-2.5 py-1 rounded-lg font-mono font-semibold border ${
                        active
                          ? 'bg-blue-600 text-white border-blue-600'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      Lần {sib.attempt_number || 1}/3 · {sib.result_code}
                    </button>
                  );
                })}
              </div>
            )}

            <AiPipelineInspector data={selectedInspector.inspectorData} />
          </div>
        </div>
      )}
    </div>
  );
}
