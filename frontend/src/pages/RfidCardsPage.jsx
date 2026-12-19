import React, { useEffect, useState, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  CreditCard,
  Radio,
  Search,
  Lock,
  Unlock,
  Ban,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  RefreshCw,
  History,
  ShieldAlert,
  Loader2,
  Ban as CancelIcon,
} from 'lucide-react';
import { rfidService } from '../services/rfidService';
import { studentService } from '../services/studentService';
import { deviceService } from '../services/deviceService';
import { authService } from '../services/authService';
import { extractErrorMessage } from '../utils/errorMapper';

const CARD_STATUS_META = {
  active: { label: 'Đang hoạt động', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  locked: { label: 'Đang bị khóa', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  revoked: { label: 'Đã thu hồi', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  lost: { label: 'Báo mất', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
};

const JOB_STATUS_META = {
  pending: { label: 'Đang chờ ESP32 nhận lệnh', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  in_progress: { label: 'Đang chờ quẹt thẻ lên RC522', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  completed: { label: 'Cấp thẻ thành công', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  failed: { label: 'Ghi thẻ thất bại', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  cancelled: { label: 'Đã hủy lệnh', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  expired: { label: 'Hết thời gian chờ', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
};

export default function RfidCardsPage() {
  const [searchParams] = useSearchParams();
  const initialStudentId = searchParams.get('student_id') || '';
  const currentUser = authService.getCurrentUser();
  const isAdmin = currentUser?.role === 'admin';

  const [activeTab, setActiveTab] = useState('issue'); // 'issue' | 'cards' | 'history'
  const [students, setStudents] = useState([]);
  const [devices, setDevices] = useState([]);
  const [cards, setCards] = useState([]);
  const [history, setHistory] = useState([]);
  const [recentJobs, setRecentJobs] = useState([]);

  const [selectedStudentId, setSelectedStudentId] = useState(initialStudentId);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [actionType, setActionType] = useState('issue_new'); // 'issue_new' | 'reissue'
  const [expiresSeconds, setExpiresSeconds] = useState(30);

  const [activeJob, setActiveJob] = useState(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [submitting, setSubmitting] = useState(false);

  const [searchCard, setSearchCard] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [uidLookup, setUidLookup] = useState('');
  const [inspectedCard, setInspectedCard] = useState(null);

  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [cardModal, setCardModal] = useState(null); // { mode: 'lock'|'revoke', card, reason, markLost }

  const loadAll = useCallback(async () => {
    try {
      const [stuRes, devRes, cardsData, histData, jobsData] = await Promise.all([
        studentService.getStudents({ limit: 300 }),
        deviceService.getDevices({ hardware_only: true }),
        rfidService.getCards(),
        rfidService.getHistory({ limit: 100 }),
        rfidService.getJobs({ limit: 15 }),
      ]);
      const stuList = stuRes.data || [];
      const devList = devRes.data || [];
      setStudents(stuList);
      setDevices(devList);
      setCards(cardsData || []);
      setHistory(histData || []);
      setRecentJobs(jobsData || []);

      if (!selectedDeviceId && devList.length > 0) {
        const preferred = devList.find((d) => d.is_actually_online) || devList[0];
        if (preferred) setSelectedDeviceId(String(preferred.id));
      }
      if (!selectedStudentId && stuList.length > 0) {
        setSelectedStudentId(String(stuList[0].id));
      }
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể tải dữ liệu thẻ RFID.'));
    } finally {
      setLoading(false);
    }
  }, [selectedDeviceId, selectedStudentId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  // Auto-select reissue if chosen student already has active card
  useEffect(() => {
    const stu = students.find((s) => String(s.id) === String(selectedStudentId));
    if (stu?.active_card_uid && stu?.active_card_status === 'active') {
      setActionType('reissue');
    } else {
      setActionType('issue_new');
    }
  }, [selectedStudentId, students]);

  // Poll active issuance job every 1.5s while pending or in_progress
  useEffect(() => {
    if (!activeJob || !['pending', 'in_progress'].includes(activeJob.status)) return undefined;

    const timer = setInterval(async () => {
      try {
        const updated = await rfidService.getJob(activeJob.job_code);
        setActiveJob(updated);
        if (updated.expires_at) {
          const remain = Math.max(0, Math.ceil((new Date(updated.expires_at).getTime() - Date.now()) / 1000));
          setSecondsLeft(remain);
        }
        if (!['pending', 'in_progress'].includes(updated.status)) {
          loadAll();
          if (updated.status === 'completed') {
            setNotice(`Cấp thẻ thành công! UID: ${updated.card_uid} đã liên kết với ${updated.mssv}.`);
          }
        }
      } catch (err) {
        setError(extractErrorMessage(err, 'Mất kết nối khi theo dõi tiến trình ghi thẻ.'));
      }
    }, 1500);

    return () => clearInterval(timer);
  }, [activeJob, loadAll]);

  const handleCreateJob = async (e) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (!selectedStudentId || !selectedDeviceId) {
      setError('Vui lòng chọn sinh viên và thiết bị ESP32.');
      return;
    }
    setSubmitting(true);
    try {
      const job = await rfidService.createIssuanceJob({
        student_id: selectedStudentId,
        device_id: selectedDeviceId,
        action_type: actionType,
        expires_in_seconds: Number(expiresSeconds) || 90,
      });
      setActiveJob(job);
      setSecondsLeft(Number(expiresSeconds) || 90);
      loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể tạo yêu cầu cấp thẻ RFID.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelJob = async (jobCode) => {
    setError(null);
    try {
      const cancelled = await rfidService.cancelJob(jobCode);
      setActiveJob(cancelled);
      setNotice(`Đã hủy yêu cầu cấp thẻ ${jobCode}.`);
      loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể hủy yêu cầu cấp thẻ.'));
    }
  };

  const handleInspectUid = async (e) => {
    e.preventDefault();
    setError(null);
    setInspectedCard(null);
    if (!uidLookup.trim()) return;
    try {
      const card = await rfidService.inspectCardByUid(uidLookup.trim());
      setInspectedCard(card);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tìm thấy thẻ với UID này.'));
    }
  };

  const handleUnlockCard = async (card) => {
    setError(null);
    setNotice(null);
    try {
      await rfidService.unlockCard(card.id, 'Mở khóa từ Dashboard');
      setNotice(`Đã mở khóa thẻ UID ${card.card_uid}.`);
      loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể mở khóa thẻ.'));
    }
  };

  const handleConfirmCardModal = async () => {
    if (!cardModal) return;
    setError(null);
    setNotice(null);
    try {
      if (cardModal.mode === 'lock') {
        await rfidService.lockCard(cardModal.card.id, cardModal.reason || 'Khóa thẻ từ Dashboard');
        setNotice(`Đã khóa thẻ UID ${cardModal.card.card_uid}.`);
      } else {
        await rfidService.revokeCard(cardModal.card.id, {
          reason: cardModal.reason || (cardModal.markLost ? 'Báo mất thẻ' : 'Thu hồi thẻ'),
          mark_lost: !!cardModal.markLost,
        });
        setNotice(`Đã ${cardModal.markLost ? 'báo mất' : 'thu hồi'} thẻ UID ${cardModal.card.card_uid}.`);
      }
      setCardModal(null);
      loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Thao tác trên thẻ thất bại.'));
    }
  };

  const selectedStudent = students.find((s) => String(s.id) === String(selectedStudentId));
  const selectedDevice = devices.find((d) => String(d.id) === String(selectedDeviceId));

  const filteredCards = cards.filter((c) => {
    const q = searchCard.trim().toLowerCase();
    const matchText = !q
      || c.card_uid?.toLowerCase().includes(q)
      || c.mssv?.toLowerCase().includes(q)
      || c.student_name?.toLowerCase().includes(q);
    const matchStatus = !statusFilter || c.status === statusFilter;
    return matchText && matchStatus;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Cấp & Quản lý Thẻ RFID</h1>
          <p className="text-sm text-slate-500 mt-1">
            Cấp thẻ trực tiếp qua ESP32-S3 + RC522, kiểm tra UID, khóa, báo mất và thu hồi thẻ.
          </p>
        </div>
        <button
          onClick={loadAll}
          className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center gap-2"
        >
          <RefreshCw className="w-4 h-4" /> Làm mới
        </button>
      </div>

      {!isAdmin && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>Bạn đang đăng nhập với quyền Giảng viên (chỉ xem). Chỉ Quản trị viên (Admin) mới được cấp mới, khóa hoặc thu hồi thẻ RFID.</span>
        </div>
      )}

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-rose-500 hover:text-rose-700 font-bold">✕</button>
        </div>
      )}

      {notice && (
        <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{notice}</span>
          </div>
          <button onClick={() => setNotice(null)} className="text-emerald-600 hover:text-emerald-800 font-bold">✕</button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-2 border-b border-slate-200 pb-1">
        {[
          { id: 'issue', label: 'Cấp / Cấp lại thẻ qua ESP32', icon: Radio },
          { id: 'cards', label: `Danh sách thẻ (${cards.length})`, icon: CreditCard },
          { id: 'history', label: `Lịch sử thẻ (${history.length})`, icon: History },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2.5 rounded-t-xl text-xs font-semibold flex items-center gap-2 border-b-2 transition-all ${
                active
                  ? 'border-blue-600 text-blue-700 bg-blue-50/50'
                  : 'border-transparent text-slate-500 hover:text-slate-700'
              }`}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
          Đang tải dữ liệu...
        </div>
      ) : activeTab === 'issue' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Form */}
          <form onSubmit={handleCreateJob} className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
            <h2 className="text-sm font-bold text-slate-800">Tạo lệnh ghi thẻ RFID từ Web</h2>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1.5">1. Chọn sinh viên</label>
              <select
                value={selectedStudentId}
                onChange={(e) => setSelectedStudentId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                {students.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.mssv} - {s.full_name} {s.active_card_uid ? `[Thẻ: ${s.active_card_uid}]` : '[Chưa có thẻ]'}
                  </option>
                ))}
              </select>
              {selectedStudent?.active_card_uid && (
                <p className="text-[11px] text-amber-700 mt-1.5 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
                  Sinh viên này đang có thẻ <b>{selectedStudent.active_card_uid}</b> ({selectedStudent.active_card_status}). Nếu mất thẻ cũ, hãy chọn <b>Cấp lại thẻ</b>.
                </p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1.5">2. Chọn thiết bị ESP32-S3 đang online</label>
              <select
                value={selectedDeviceId}
                onChange={(e) => setSelectedDeviceId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                {devices.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.device_code} - {d.device_name} ({d.is_actually_online ? 'ONLINE' : 'OFFLINE'})
                  </option>
                ))}
              </select>
              {selectedDevice && !selectedDevice.is_actually_online && (
                <p className="text-[11px] text-rose-600 mt-1">
                  Thiết bị đang OFFLINE. Hãy bật ESP32 ở Mode 0 và đợi heartbeat trước khi gửi lệnh.
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1.5">3. Hình thức</label>
                <select
                  value={actionType}
                  onChange={(e) => setActionType(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="issue_new">Cấp thẻ mới</option>
                  <option value="reissue">Cấp lại (báo mất thẻ cũ)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1.5">Timeout chờ thẻ (giây)</label>
                <input
                  type="number"
                  min={20}
                  max={300}
                  value={expiresSeconds}
                  onChange={(e) => setExpiresSeconds(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={!isAdmin || submitting || (activeJob && ['pending', 'in_progress'].includes(activeJob.status))}
              className="w-full py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-semibold shadow-sm flex items-center justify-center gap-2"
            >
              {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Radio className="w-4 h-4" />}
              Gửi lệnh cấp thẻ tới ESP32
            </button>
          </form>

          {/* Right: Live job status + UID lookup */}
          <div className="lg:col-span-7 space-y-5">
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-bold text-slate-800">Trạng thái lệnh cấp thẻ hiện tại</h2>
                {activeJob && ['pending', 'in_progress'].includes(activeJob.status) && isAdmin && (
                  <button
                    onClick={() => handleCancelJob(activeJob.job_code)}
                    className="px-3 py-1 rounded-lg bg-rose-50 text-rose-700 border border-rose-200 text-xs font-semibold hover:bg-rose-100 flex items-center gap-1"
                  >
                    <CancelIcon className="w-3.5 h-3.5" /> Hủy lệnh
                  </button>
                )}
              </div>

              {!activeJob ? (
                <div className="p-6 rounded-xl bg-slate-50 border border-dashed border-slate-200 text-center text-xs text-slate-500">
                  Chưa có lệnh nào đang chạy. Chọn sinh viên và thiết bị ESP32 rồi nhấn <b>Gửi lệnh cấp thẻ</b>.
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-slate-700">{activeJob.job_code}</span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${(JOB_STATUS_META[activeJob.status] || JOB_STATUS_META.pending).cls}`}>
                      {(JOB_STATUS_META[activeJob.status] || { label: activeJob.status }).label}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-slate-50 p-3 rounded-xl border border-slate-100">
                    <div>
                      <span className="text-slate-400 block">Sinh viên</span>
                      <b className="text-slate-800">{activeJob.mssv}</b>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Họ tên</span>
                      <b className="text-slate-800 truncate block">{activeJob.student_name}</b>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Thiết bị</span>
                      <b className="text-slate-800">{activeJob.device_code}</b>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Thời gian còn</span>
                      <b className="text-blue-700 flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5" />
                        {['pending', 'in_progress'].includes(activeJob.status) ? `${secondsLeft}s` : '—'}
                      </b>
                    </div>
                  </div>
                  {activeJob.status === 'in_progress' && (
                    <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
                      ESP32 đang hiển thị yêu cầu trên màn hình TFT. Hãy đặt <b>thẻ trắng MIFARE Classic 1K</b> lên đầu đọc RC522 ngay!
                    </div>
                  )}
                  {activeJob.status === 'completed' && (
                    <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 shrink-0" />
                      <span>Ghi Block 4 và xác minh thành công! UID thẻ: <b className="font-mono">{activeJob.card_uid}</b></span>
                    </div>
                  )}
                  {activeJob.status === 'failed' && (
                    <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
                      <XCircle className="w-4 h-4 shrink-0" />
                      <span>[{activeJob.failure_code}] {activeJob.failure_reason}</span>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Quick Inspect by UID */}
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h2 className="text-sm font-bold text-slate-800">Kiểm tra nhanh thông tin thẻ theo UID</h2>
              <form onSubmit={handleInspectUid} className="flex gap-2">
                <input
                  type="text"
                  value={uidLookup}
                  onChange={(e) => setUidLookup(e.target.value)}
                  placeholder="Nhập UID thẻ (VD: 77951696)..."
                  className="flex-1 px-3 py-2 rounded-xl border border-slate-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold flex items-center gap-1.5"
                >
                  <Search className="w-3.5 h-3.5" /> Tra cứu UID
                </button>
              </form>
              {inspectedCard && (
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-slate-800">{inspectedCard.card_uid}</span>
                    <span className="mx-2 text-slate-400">|</span>
                    <span className="font-semibold text-slate-700">{inspectedCard.mssv} - {inspectedCard.student_name}</span>
                  </div>
                  <span className={`px-2 py-0.5 rounded-full border font-semibold ${(CARD_STATUS_META[inspectedCard.status] || CARD_STATUS_META.active).cls}`}>
                    {(CARD_STATUS_META[inspectedCard.status] || { label: inspectedCard.status }).label}
                  </span>
                </div>
              )}
            </div>

            {/* Recent Jobs */}
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
              <h2 className="text-sm font-bold text-slate-800 mb-3">Yêu cầu cấp thẻ gần đây</h2>
              {recentJobs.length === 0 ? (
                <p className="text-xs text-slate-500">Chưa có yêu cầu cấp thẻ nào.</p>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto">
                  {recentJobs.map((j) => (
                    <div key={j.id} className="flex items-center justify-between text-xs p-2.5 rounded-xl bg-slate-50 border border-slate-100">
                      <div>
                        <span className="font-mono font-semibold text-slate-700">{j.job_code}</span>
                        <span className="mx-2 text-slate-400">•</span>
                        <span className="font-medium text-slate-800">{j.mssv}</span>
                        {j.card_uid && <span className="ml-2 font-mono text-slate-500">({j.card_uid})</span>}
                      </div>
                      <span className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${(JOB_STATUS_META[j.status] || JOB_STATUS_META.pending).cls}`}>
                        {(JOB_STATUS_META[j.status] || { label: j.status }).label}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : activeTab === 'cards' ? (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="p-4 border-b border-slate-100 flex flex-wrap gap-3 items-center justify-between">
            <div className="relative flex-1 min-w-[220px] max-w-md">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchCard}
                onChange={(e) => setSearchCard(e.target.value)}
                placeholder="Tìm theo UID thẻ, MSSV, họ tên..."
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-slate-50"
            >
              <option value="">Tất cả trạng thái</option>
              <option value="active">Đang hoạt động</option>
              <option value="locked">Đang bị khóa</option>
              <option value="revoked">Đã thu hồi</option>
              <option value="lost">Đã báo mất</option>
            </select>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">UID Thẻ</th>
                  <th className="px-4 py-3">MSSV</th>
                  <th className="px-4 py-3">Sinh viên</th>
                  <th className="px-4 py-3">Lớp</th>
                  <th className="px-4 py-3">Trạng thái</th>
                  <th className="px-4 py-3">Ngày cấp</th>
                  <th className="px-4 py-3 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredCards.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-500">Không có thẻ RFID phù hợp.</td>
                  </tr>
                ) : (
                  filteredCards.map((c) => {
                    const meta = CARD_STATUS_META[c.status] || { label: c.status, cls: 'bg-slate-100 text-slate-700 border-slate-200' };
                    return (
                      <tr key={c.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-mono font-bold text-slate-800">{c.card_uid}</td>
                        <td className="px-4 py-3 font-mono text-slate-700">{c.mssv}</td>
                        <td className="px-4 py-3 font-medium text-slate-800">{c.student_name}</td>
                        <td className="px-4 py-3 text-slate-600">{c.class_name || '—'}</td>
                        <td className="px-4 py-3">
                          <span className={`px-2 py-0.5 rounded-full border font-semibold ${meta.cls}`}>{meta.label}</span>
                        </td>
                        <td className="px-4 py-3 text-slate-500">
                          {c.issued_at ? new Date(c.issued_at).toLocaleString('vi-VN') : '—'}
                        </td>
                        <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                          {isAdmin && c.status === 'active' && (
                            <button
                              onClick={() => setCardModal({ mode: 'lock', card: c, reason: '', markLost: false })}
                              className="px-2.5 py-1 rounded-lg bg-amber-50 text-amber-700 border border-amber-200 hover:bg-amber-100 inline-flex items-center gap-1"
                            >
                              <Lock className="w-3 h-3" /> Khóa
                            </button>
                          )}
                          {isAdmin && c.status === 'locked' && (
                            <button
                              onClick={() => handleUnlockCard(c)}
                              className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 inline-flex items-center gap-1"
                            >
                              <Unlock className="w-3 h-3" /> Mở khóa
                            </button>
                          )}
                          {isAdmin && ['active', 'locked'].includes(c.status) && (
                            <button
                              onClick={() => setCardModal({ mode: 'revoke', card: c, reason: '', markLost: false })}
                              className="px-2.5 py-1 rounded-lg bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 inline-flex items-center gap-1"
                            >
                              <Ban className="w-3 h-3" /> Thu hồi
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Thời gian</th>
                  <th className="px-4 py-3">Hành động</th>
                  <th className="px-4 py-3">UID Thẻ</th>
                  <th className="px-4 py-3">Sinh viên</th>
                  <th className="px-4 py-3">Thiết bị</th>
                  <th className="px-4 py-3">Người thực hiện</th>
                  <th className="px-4 py-3">Chi tiết</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-500">Chưa có lịch sử thao tác thẻ.</td>
                  </tr>
                ) : (
                  history.map((h) => (
                    <tr key={h.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                        {h.created_at ? new Date(h.created_at).toLocaleString('vi-VN') : '—'}
                      </td>
                      <td className="px-4 py-3 font-semibold text-slate-800">{h.action}</td>
                      <td className="px-4 py-3 font-mono text-slate-700">{h.card_uid}</td>
                      <td className="px-4 py-3 text-slate-700">{h.mssv ? `${h.mssv} - ${h.student_name || ''}` : '—'}</td>
                      <td className="px-4 py-3 font-mono text-slate-600">{h.device_code || '—'}</td>
                      <td className="px-4 py-3 text-slate-600">{h.performed_by_name || 'Hệ thống'}</td>
                      <td className="px-4 py-3 text-slate-500">{h.details || '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Lock / Revoke Modal */}
      {cardModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-800">
              {cardModal.mode === 'lock' ? 'Khóa thẻ RFID' : 'Thu hồi / Báo mất thẻ RFID'}
            </h3>
            <p className="text-xs text-slate-600">
              Thẻ UID: <b className="font-mono">{cardModal.card.card_uid}</b> — Sinh viên: <b>{cardModal.card.mssv}</b>
            </p>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Lý do</label>
              <input
                type="text"
                value={cardModal.reason}
                onChange={(e) => setCardModal((prev) => ({ ...prev, reason: e.target.value }))}
                placeholder="Nhập lý do..."
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            {cardModal.mode === 'revoke' && (
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={cardModal.markLost}
                  onChange={(e) => setCardModal((prev) => ({ ...prev, markLost: e.target.checked }))}
                />
                Đánh dấu thẻ này là <b>Báo mất (lost)</b>
              </label>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setCardModal(null)}
                className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Hủy
              </button>
              <button
                onClick={handleConfirmCardModal}
                className={`px-4 py-2 rounded-xl text-xs font-semibold text-white ${
                  cardModal.mode === 'lock' ? 'bg-amber-600 hover:bg-amber-700' : 'bg-rose-600 hover:bg-rose-700'
                }`}
              >
                Xác nhận
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
