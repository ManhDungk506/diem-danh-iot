import React, { useState, useEffect, useCallback } from 'react';
import {
  Cpu,
  RefreshCw,
  CheckCircle2,
  Link2,
  KeyRound,
  Plus,
  Power,
  AlertTriangle,
  ScrollText,
  Copy,
  Radio,
} from 'lucide-react';
import { deviceService } from '../services/deviceService';
import { sessionService } from '../services/sessionService';
import { authService } from '../services/authService';
import { extractErrorMessage } from '../utils/errorMapper';

const SEVERITY_BADGE = {
  info: 'bg-blue-50 text-blue-700 border-blue-200',
  warning: 'bg-amber-50 text-amber-700 border-amber-200',
  error: 'bg-rose-50 text-rose-700 border-rose-200',
  critical: 'bg-rose-100 text-rose-800 border-rose-300 font-bold',
};

export default function DevicesPage() {
  const isAdmin = authService.getCurrentUser()?.role === 'admin';
  const [devices, setDevices] = useState(null);
  const [activeSessions, setActiveSessions] = useState([]);
  const [logs, setLogs] = useState(null);
  const [severityFilter, setSeverityFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [statusMessage, setStatusMessage] = useState(null);
  const [error, setError] = useState(null);
  const [issuedApiKey, setIssuedApiKey] = useState(null);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [newDevice, setNewDevice] = useState({ device_code: '', device_name: '', location: '' });
  const fetchData = useCallback(async () => {
    const requests = [
      ['thiết bị', deviceService.getDevices({ hardware_only: true }), setDevices],
      ['buổi học đang mở', sessionService.getSessions({ status: 'active' }), setActiveSessions],
    ];
    if (isAdmin) {
      requests.push(['nhật ký thiết bị', deviceService.getDeviceLogs({ severity: severityFilter || undefined, limit: 40 }), setLogs]);
    }
    const results = await Promise.allSettled(requests.map(([, request]) => request));
    const errors = [];
    results.forEach((result, index) => {
      const [label, , setData] = requests[index];
      if (result.status === 'fulfilled') setData(result.value.data);
      else errors.push(`Không tải được ${label}. ${extractErrorMessage(result.reason, 'Vui lòng thử lại.')}`);
    });
    setError(errors.join(' ') || null);
    setLoading(false);
  }, [severityFilter, isAdmin]);

  useEffect(() => {
    fetchData();
    const timer = setInterval(fetchData, 5000);
    return () => clearInterval(timer);
  }, [fetchData]);

  const handleAssignSession = async (deviceId, sessionId) => {
    setError(null);
    try {
      const res = await deviceService.assignSession(deviceId, sessionId || null);
      setStatusMessage(
        res.data.current_session_code
          ? `Đã gắn thiết bị ${res.data.device_code} vào buổi học ${res.data.current_session_code}`
          : `Đã gỡ buổi học khỏi thiết bị ${res.data.device_code}`
      );
      fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể gắn buổi học cho thiết bị.'));
    }
  };

  const handleToggleDeviceStatus = async (dev) => {
    setError(null);
    const nextStatus = dev.status === 'disabled' ? 'offline' : 'disabled';
    try {
      await deviceService.updateStatus(dev.id, nextStatus);
      setStatusMessage(`Đã ${nextStatus === 'disabled' ? 'vô hiệu hóa' : 'kích hoạt lại'} thiết bị ${dev.device_code}.`);
      fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể đổi trạng thái thiết bị.'));
    }
  };

  const handleRotateApiKey = async (dev) => {
    setError(null);
    try {
      const res = await deviceService.rotateApiKey(dev.id);
      setIssuedApiKey(res.data);
      fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể cấp API Key cho thiết bị.'));
    }
  };

  const handleCreateDevice = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await deviceService.createDevice({
        device_code: newDevice.device_code.trim(),
        device_name: newDevice.device_name.trim(),
        device_type: 'esp32_hardware',
        location: newDevice.location.trim() || null,
      });
      setIsAddOpen(false);
      setNewDevice({ device_code: '', device_name: '', location: '' });
      setStatusMessage('Đã đăng ký thiết bị ESP32-S3 mới.');
      fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không thể đăng ký thiết bị mới.'));
    }
  };

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Quản lý thiết bị ESP32-S3 và nhật ký phần cứng</h2>
          <p className="text-sm text-slate-500 mt-1">
            Thiết bị gửi tín hiệu kết nối định kỳ mỗi 15 giây.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={fetchData}
            className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Làm mới
          </button>
          {isAdmin && (
            <button
              onClick={() => setIsAddOpen(true)}
              className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold flex items-center gap-1.5 shadow-sm"
            >
              <Plus className="w-4 h-4" /> Đăng ký ESP32 mới
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 text-rose-700 border border-rose-200 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="font-bold">✕</button>
        </div>
      )}

      {statusMessage && (
        <div className="p-3.5 rounded-xl bg-blue-50 text-blue-800 text-xs flex items-center justify-between border border-blue-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0 text-blue-600" />
            <span>{statusMessage}</span>
          </div>
          <button onClick={() => setStatusMessage(null)} className="font-bold">✕</button>
        </div>
      )}

      {/* Danh sách thiết bị ESP32-S3 thật */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <Cpu className="w-5 h-5 text-blue-600" />
            <h3 className="font-bold text-slate-800 text-sm">Danh sách trạm ESP32-S3{devices && ` (${devices.length})`}</h3>
          </div>
          <span className="text-[11px] text-slate-500 flex items-center gap-1.5">
            <Radio className="w-3.5 h-3.5 text-emerald-600" /> Đồng bộ heartbeat tự động (5s)
          </span>
        </div>

        {devices === null ? (
          <p className="text-xs text-slate-500 py-6 text-center">{loading ? 'Đang tải thiết bị…' : 'Chưa tải được danh sách thiết bị.'}</p>
        ) : devices.length === 0 ? (
          <p className="text-xs text-slate-500 py-6 text-center">Chưa có thiết bị phần cứng ESP32 nào được đăng ký.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            {devices.map((dev) => (
              <div key={dev.id} className="p-4 rounded-2xl border border-slate-200 bg-slate-50/40 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-bold font-mono text-sm text-slate-900">{dev.device_code}</span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                          dev.status === 'disabled'
                            ? 'bg-rose-50 text-rose-700 border-rose-200'
                            : dev.is_actually_online
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-slate-100 text-slate-600 border-slate-200'
                        }`}
                      >
                        {dev.status === 'disabled' ? 'Đã vô hiệu hóa' : dev.is_actually_online ? 'Trực tuyến' : 'Ngoại tuyến'}
                      </span>
                      {dev.has_api_key && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200">
                          X-Device-Key
                        </span>
                      )}
                    </div>
                    <div className="text-slate-600 font-medium mt-1">{dev.device_name}</div>
                    <div className="text-[11px] text-slate-500 mt-1 flex flex-wrap gap-x-3 gap-y-0.5">
                      <span>IP: <b>{dev.ip_address || '—'}</b></span>
                      <span>FW: <b>{dev.firmware_version || '—'}</b></span>
                      <span>FSM: <b>{dev.current_mode || '—'}</b></span>
                      <span>Wi-Fi: {dev.wifi_rssi == null ? 'Chưa có dữ liệu' : `${dev.wifi_rssi} dBm`}</span>
                      <span>RC522: {dev.rfid_ok == null ? 'Chưa có dữ liệu' : dev.rfid_ok ? 'Sẵn sàng' : 'Lỗi'}</span>
                      <span>OV3660: {dev.camera_ok == null ? 'Chưa có dữ liệu' : dev.camera_ok ? 'Sẵn sàng' : 'Lỗi'}</span>
                      <span>TFT: {dev.tft_ok == null ? 'Chưa xác minh' : dev.tft_ok ? 'Sẵn sàng' : 'Lỗi'}</span>
                      <span>Heartbeat: <b>{dev.last_heartbeat_at ? new Date(dev.last_heartbeat_at).toLocaleString('vi-VN') : 'Chưa từng kết nối'}</b></span>
                    </div>
                  </div>

                  {isAdmin && (
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleRotateApiKey(dev)}
                        title="Cấp / Đổi X-Device-Key"
                        className="px-2.5 py-1.5 rounded-xl bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-medium border border-indigo-200 flex items-center gap-1"
                      >
                        <KeyRound className="w-3.5 h-3.5" /> API Key
                      </button>
                      <button
                        onClick={() => handleToggleDeviceStatus(dev)}
                        title={dev.status === 'disabled' ? 'Kích hoạt thiết bị' : 'Vô hiệu hóa thiết bị'}
                        className={`px-2.5 py-1.5 rounded-xl font-medium border flex items-center gap-1 ${
                          dev.status === 'disabled'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-rose-50 text-rose-700 border-rose-200'
                        }`}
                      >
                        <Power className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-2 bg-white p-2.5 rounded-xl border border-slate-200">
                  <Link2 className="w-3.5 h-3.5 text-blue-600 shrink-0" />
                  <span className="text-[11px] font-semibold text-slate-600 shrink-0">Buổi đang gắn:</span>
                  <select
                    disabled={!isAdmin}
                    value={dev.current_session_id || ''}
                    onChange={(e) => handleAssignSession(dev.id, e.target.value)}
                    className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 text-xs text-slate-800 font-medium"
                  >
                    <option value="">-- Tự động (nếu chỉ có 1 buổi đang mở hợp lệ) --</option>
                    {activeSessions.map((ses) => (
                      <option key={ses.id} value={ses.id}>
                        [{ses.session_code}] {ses.subject_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Nhật ký hoạt động / lỗi thiết bị thật */}
      {isAdmin && <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ScrollText className="w-4 h-4 text-slate-700" />
            <h3 className="text-sm font-bold text-slate-800">Nhật ký sự kiện và lỗi phần cứng ESP32{logs && ` (${logs.length})`}</h3>
          </div>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-slate-50"
          >
            <option value="">Tất cả mức độ</option>
            <option value="info">Info</option>
            <option value="warning">Warning</option>
            <option value="error">Error</option>
            <option value="critical">Critical</option>
          </select>
        </div>
        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200 sticky top-0">
              <tr>
                <th className="px-4 py-2.5">Thời gian</th>
                <th className="px-4 py-2.5">Thiết bị</th>
                <th className="px-4 py-2.5">Mức độ</th>
                <th className="px-4 py-2.5">Loại sự kiện</th>
                <th className="px-4 py-2.5">Nội dung</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs === null || logs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                    {logs ? 'Chưa có sự kiện nào được ghi nhận.' : loading ? 'Đang tải nhật ký…' : 'Chưa tải được nhật ký thiết bị.'}
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 text-slate-500 whitespace-nowrap">
                      {log.created_at ? new Date(log.created_at).toLocaleString('vi-VN') : '—'}
                    </td>
                    <td className="px-4 py-2.5 font-mono font-semibold text-slate-700">{log.device_code || '—'}</td>
                    <td className="px-4 py-2.5">
                      <span className={`px-2 py-0.5 rounded-full border text-[10px] uppercase ${SEVERITY_BADGE[log.severity] || SEVERITY_BADGE.info}`}>
                        {log.severity}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-700">{log.event_type}</td>
                    <td className="px-4 py-2.5 text-slate-600">{log.message || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>}

      {/* Modal Đăng ký thiết bị mới */}
      {isAddOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <form onSubmit={handleCreateDevice} className="bg-white rounded-2xl max-w-md w-full p-5 space-y-4 shadow-xl">
            <h3 className="text-base font-bold text-slate-800">Đăng ký thiết bị ESP32-S3 mới</h3>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Mã thiết bị (device_code) *</label>
              <input
                type="text"
                required
                value={newDevice.device_code}
                onChange={(e) => setNewDevice((p) => ({ ...p, device_code: e.target.value }))}
                placeholder="VD: DEV_ESP32_S3_02"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Tên thiết bị *</label>
              <input
                type="text"
                required
                value={newDevice.device_name}
                onChange={(e) => setNewDevice((p) => ({ ...p, device_name: e.target.value }))}
                placeholder="VD: Trạm điểm danh Phòng C201"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Vị trí lắp đặt</label>
              <input
                type="text"
                value={newDevice.location}
                onChange={(e) => setNewDevice((p) => ({ ...p, location: e.target.value }))}
                placeholder="VD: Cổng trước phòng C201"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setIsAddOpen(false)} className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold">Hủy</button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold">Lưu thiết bị</button>
            </div>
          </form>
        </div>
      )}

      {/* Modal hiển thị X-Device-Key vừa cấp */}
      {issuedApiKey && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-5 space-y-3 shadow-xl">
            <h3 className="text-base font-bold text-slate-800">X-Device-Key cho {issuedApiKey.device_code}</h3>
            <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-xl p-2.5">
              {issuedApiKey.message} Hãy sao chép và dán vào <code>#define DEVICE_API_KEY</code> trong <code>config.h</code> rồi nạp lại firmware.
            </p>
            <div className="flex items-center gap-2 bg-slate-900 text-emerald-400 p-3 rounded-xl font-mono text-xs break-all">
              <span className="flex-1">{issuedApiKey.api_key}</span>
              <button
                onClick={() => navigator.clipboard?.writeText(issuedApiKey.api_key)}
                className="px-2 py-1 rounded bg-slate-800 text-white hover:bg-slate-700 flex items-center gap-1 shrink-0"
              >
                <Copy className="w-3.5 h-3.5" /> Copy
              </button>
            </div>
            <div className="flex justify-end">
              <button onClick={() => setIssuedApiKey(null)} className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold">
                Đã lưu xong
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
