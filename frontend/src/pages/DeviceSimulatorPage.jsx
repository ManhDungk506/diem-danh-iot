import React, { useState, useEffect } from 'react';
import { Cpu, Wifi, Radio, Volume2, Play, RefreshCw, Send, CheckCircle2 } from 'lucide-react';
import { deviceService } from '../services/deviceService';
import { useBuzzer } from '../hooks/useBuzzer';
import LCDSimulator from '../components/LCDSimulator';

export default function DeviceSimulatorPage() {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [heartbeatStatus, setHeartbeatStatus] = useState(null);
  const { playSuccessBeep, playErrorBeep } = useBuzzer();

  // Trạng thái LCD mô phỏng thử nghiệm
  const [customLcd, setCustomLcd] = useState({
    lcd_line1: '-- ESP32 IOT LAB --',
    lcd_line2: 'IP: 192.168.1.105',
    lcd_line3: 'TRANG THAI: ONLINE',
    lcd_line4: 'SAN SANG QUET THE',
    led_color: 'green',
    buzzer_action: 'none'
  });

  const fetchDevices = async () => {
    try {
      setLoading(true);
      const res = await deviceService.getDevices();
      setDevices(res.data);
    } catch (err) {
      console.error('Lỗi tải thiết bị:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDevices();
  }, []);

  const handleSendHeartbeat = async (deviceCode) => {
    try {
      const res = await deviceService.sendHeartbeat(deviceCode);
      setHeartbeatStatus(`Đã gửi heartbeat cho ${deviceCode}: OK lúc ${new Date().toLocaleTimeString()}`);
      fetchDevices();
    } catch (err) {
      setHeartbeatStatus(`Gửi heartbeat thất bại: ${err.message}`);
    }
  };

  const simulateSuccess = () => {
    setCustomLcd({
      lcd_line1: 'ATTENDANCE DEVICE',
      lcd_line2: 'MSSV: 22123456',
      lcd_line3: 'STATUS: SUCCESS',
      lcd_line4: 'LED: GREEN | BEEP',
      led_color: 'green',
      buzzer_action: 'short_beep'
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
      buzzer_action: 'error_beep'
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
      buzzer_action: 'error_beep'
    });
    playErrorBeep();
  };

  return (
    <div className="space-y-8 max-w-5xl">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Mô Phỏng & Kiểm Thử Thiết Bị IoT (Hardware Playground)</h2>
        <p className="text-sm text-slate-500 mt-1">
          Môi trường mô phỏng màn hình LCD 20x4, LED trạng thái và còi Buzzer chuẩn bị kết nối ESP32.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        {/* Khối LCD Simulator */}
        <div className="space-y-4">
          <LCDSimulator lcdState={customLcd} />

          {/* Nút mô phỏng các trạng thái thiết bị */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h4 className="font-bold text-xs text-slate-700 uppercase tracking-wider">Kích hoạt kịch bản thử nghiệm:</h4>
            <div className="grid grid-cols-3 gap-2">
              <button
                onClick={simulateSuccess}
                className="py-2.5 px-3 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 font-bold text-xs border border-emerald-200 transition-all text-center"
              >
                Kịch bản Thành Công (Green LED + Beep)
              </button>
              <button
                onClick={simulateFailure}
                className="py-2.5 px-3 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-800 font-bold text-xs border border-rose-200 transition-all text-center"
              >
                Kịch bản Lỗi Sai Mặt (Red LED + Double Beep)
              </button>
              <button
                onClick={simulateDuplicate}
                className="py-2.5 px-3 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-800 font-bold text-xs border border-amber-200 transition-all text-center"
              >
                Kịch bản Trùng Lặp (Yellow LED)
              </button>
            </div>
          </div>
        </div>

        {/* Danh sách thiết bị IoT đã đăng ký */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Cpu className="w-5 h-5 text-blue-600" />
              <h3 className="font-bold text-slate-800 text-sm">Danh Sách Trạm & Thiết Bị Điểm Danh</h3>
            </div>
            <button onClick={fetchDevices} className="text-slate-400 hover:text-slate-600">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          {heartbeatStatus && (
            <div className="p-3 rounded-xl bg-blue-50 text-blue-800 text-xs flex items-center gap-2 border border-blue-200">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-blue-600" />
              <span>{heartbeatStatus}</span>
            </div>
          )}

          <div className="divide-y divide-slate-100 text-xs">
            {devices.map((dev) => (
              <div key={dev.id} className="py-3.5 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold font-mono text-slate-900">{dev.device_code}</span>
                    <span className={`w-2 h-2 rounded-full ${dev.status === 'online' ? 'bg-emerald-500' : 'bg-slate-300'}`} />
                  </div>
                  <div className="text-slate-500 mt-0.5">{dev.device_name}</div>
                  <div className="text-[10px] text-slate-400 font-mono mt-0.5">Loại: {dev.device_type}</div>
                </div>

                <button
                  onClick={() => handleSendHeartbeat(dev.device_code)}
                  className="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-blue-50 text-slate-700 hover:text-blue-700 font-medium text-xs border border-slate-200 flex items-center gap-1 transition-colors"
                >
                  <Wifi className="w-3.5 h-3.5" /> Gửi Heartbeat
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
