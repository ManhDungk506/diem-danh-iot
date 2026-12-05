import React, { useState, useEffect } from 'react';
import { Cpu, Wifi, RefreshCw, CheckCircle2, Link2 } from 'lucide-react';
import { deviceService } from '../services/deviceService';
import { sessionService } from '../services/sessionService';
import { useBuzzer } from '../hooks/useBuzzer';
import LCDSimulator from '../components/LCDSimulator';

export default function DeviceSimulatorPage() {
  const [devices, setDevices] = useState([]);
  const [activeSessions, setActiveSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusMessage, setStatusMessage] = useState(null);
  const { playSuccessBeep, playErrorBeep } = useBuzzer();

  const [customLcd, setCustomLcd] = useState({
    lcd_line1: '-- ESP32-S3 IOT --',
    lcd_line2: 'ST7789 + RC522',
    lcd_line3: 'TRANG THAI: ONLINE',
    lcd_line4: 'SAN SANG QUET THE',
    led_color: 'green',
    buzzer_action: 'none',
  });

  const fetchData = async () => {
    try {
      setLoading(true);
      const [resDev, resSes] = await Promise.all([
        deviceService.getDevices(),
        sessionService.getSessions({ status: 'active' }),
      ]);
      setDevices(resDev.data);
      setActiveSessions(resSes.data);
    } catch (err) {
      console.error('Lỗi tải thiết bị:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleAssignSession = async (deviceId, sessionId) => {
    try {
      const res = await deviceService.assignSession(deviceId, sessionId || null);
      setStatusMessage(
        res.data.current_session_code
          ? `Đã gắn thiết bị ${res.data.device_code} vào buổi học ${res.data.current_session_code}`
          : `Đã gỡ buổi học khỏi thiết bị ${res.data.device_code}`
      );
      fetchData();
    } catch (err) {
      setStatusMessage(err.response?.data?.detail?.message || 'Không thể gắn buổi học.');
    }
  };

  const handleSendHeartbeat = async (deviceCode) => {
    try {
      await deviceService.sendHeartbeat(deviceCode);
      setStatusMessage(`Đã gửi heartbeat cho ${deviceCode}: OK lúc ${new Date().toLocaleTimeString('vi-VN')}`);
      fetchData();
    } catch (err) {
      setStatusMessage(`Gửi heartbeat thất bại: ${err.message}`);
    }
  };

  const simulateSuccess = () => {
    setCustomLcd({
      lcd_line1: 'ATTENDANCE DEVICE',
      lcd_line2: 'MSSV: 22123456',
      lcd_line3: 'STATUS: SUCCESS',
      lcd_line4: 'LED: GREEN | BEEP',
      led_color: 'green',
      buzzer_action: 'short_beep',
    });
    playSuccessBeep();
  };

  const simulateFailure = () => {
    setCustomLcd({
      lcd_line1: 'ATTENDANCE DEVICE',
      lcd_line2: 'MSSV: 22123456',
      lcd_line3: 'STATUS: FAILED',
      lcd_line4: 'FACE MISMATCH',
      led_color: 'red',
      buzzer_action: 'error_beep',
    });
    playErrorBeep();
  };

  const simulateDuplicate = () => {
    setCustomLcd({
      lcd_line1: 'ATTENDANCE DEVICE',
      lcd_line2: 'MSSV: 22123456',
      lcd_line3: 'ALREADY ATTENDED',
      lcd_line4: 'WARNING TRUNG LAP',
      led_color: 'yellow',
      buzzer_action: 'error_beep',
    });
    playErrorBeep();
  };

  return (
    <div className="space-y-8 max-w-5xl">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Quản Lý Thiết Bị IoT & Mô Phỏng (ESP32-S3)</h2>
        <p className="text-sm text-slate-500 mt-1">
          Gắn cứng mỗi thiết bị ESP32-S3 vào đúng buổi học đang mở để tránh nhầm lẫn khi có nhiều lớp học song song.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        {/* Khối LCD Simulator */}
        <div className="space-y-4">
          <LCDSimulator lcdState={customLcd} />

          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h4 className="font-bold text-xs text-slate-700 uppercase tracking-wider">Kích hoạt kịch bản thử nghiệm:</h4>
            <div className="grid grid-cols-3 gap-2">
              <button
                onClick={simulateSuccess}
                className="py-2.5 px-3 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 font-bold text-xs border border-emerald-200 text-center"
              >
                Thành Công (Green LED)
              </button>
              <button
                onClick={simulateFailure}
                className="py-2.5 px-3 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-800 font-bold text-xs border border-rose-200 text-center"
              >
                Sai Khuôn Mặt (Red LED)
              </button>
              <button
                onClick={simulateDuplicate}
                className="py-2.5 px-3 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-800 font-bold text-xs border border-amber-200 text-center"
              >
                Trùng Lặp (Yellow LED)
              </button>
            </div>
          </div>
        </div>

        {/* Danh sách thiết bị IoT & Gắn buổi học */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Cpu className="w-5 h-5 text-blue-600" />
              <h3 className="font-bold text-slate-800 text-sm">Danh Sách Thiết Bị & Gán Buổi Học</h3>
            </div>
            <button onClick={fetchData} className="text-slate-400 hover:text-slate-600">
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          {statusMessage && (
            <div className="p-3 rounded-xl bg-blue-50 text-blue-800 text-xs flex items-center gap-2 border border-blue-200">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-blue-600" />
              <span>{statusMessage}</span>
            </div>
          )}

          <div className="divide-y divide-slate-100 text-xs">
            {devices.map((dev) => (
              <div key={dev.id} className="py-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold font-mono text-slate-900">{dev.device_code}</span>
                      <span className={`w-2 h-2 rounded-full ${dev.status === 'online' ? 'bg-emerald-500' : 'bg-slate-300'}`} />
                    </div>
                    <div className="text-slate-500 mt-0.5">{dev.device_name}</div>
                  </div>

                  <button
                    onClick={() => handleSendHeartbeat(dev.device_code)}
                    className="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-blue-50 text-slate-700 hover:text-blue-700 font-medium text-xs border border-slate-200 flex items-center gap-1"
                  >
                    <Wifi className="w-3.5 h-3.5" /> Heartbeat
                  </button>
                </div>

                <div className="flex items-center gap-2 bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                  <Link2 className="w-3.5 h-3.5 text-blue-600 shrink-0" />
                  <span className="text-[11px] font-semibold text-slate-600 shrink-0">Buổi đang gắn:</span>
                  <select
                    value={dev.current_session_id || ''}
                    onChange={(e) => handleAssignSession(dev.id, e.target.value)}
                    className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs text-slate-800 font-medium"
                  >
                    <option value="">-- Tự động (nếu chỉ 1 buổi mở) --</option>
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
        </div>
      </div>
    </div>
  );
}
