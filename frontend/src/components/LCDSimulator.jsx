import React from 'react';
import { Volume2, Radio } from 'lucide-react';
import { useBuzzer } from '../hooks/useBuzzer';

export default function LCDSimulator({
  lcdState = {
    lcd_line1: '-- THIET BI SAN SANG --',
    lcd_line2: 'DUA THE QR VAO CAMERA',
    lcd_line3: 'NHIN THANG VAO WEBCAM',
    lcd_line4: 'HE THONG DIEM DANH IOT',
    led_color: 'off',
    buzzer_action: 'none'
  }
}) {
  const { playSuccessBeep, playErrorBeep } = useBuzzer();

  const getLedClass = (color) => {
    switch (color) {
      case 'green':
        return 'led-glow-green';
      case 'red':
        return 'led-glow-red';
      case 'yellow':
        return 'led-glow-yellow';
      default:
        return 'led-off';
    }
  };

  return (
    <div className="bg-slate-900 border border-slate-700 rounded-2xl p-5 shadow-xl text-slate-100">
      <div className="flex items-center justify-between mb-4 border-b border-slate-800 pb-3">
        <div className="flex items-center gap-2">
          <Radio className="w-5 h-5 text-blue-400" />
          <span className="font-bold text-sm tracking-wide text-slate-200">MÔ PHỎNG THIẾT BỊ IOT (LCD 20x4 & LED)</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={playSuccessBeep}
            title="Thử tiếng còi thành công"
            className="text-xs px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-emerald-400 flex items-center gap-1 border border-slate-700"
          >
            <Volume2 className="w-3 h-3" /> Beep OK
          </button>
          <button
            onClick={playErrorBeep}
            title="Thử tiếng còi cảnh báo lỗi"
            className="text-xs px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-rose-400 flex items-center gap-1 border border-slate-700"
          >
            <Volume2 className="w-3 h-3" /> Beep Lỗi
          </button>
        </div>
      </div>

      {/* Màn hình LCD 20x4 mô phỏng */}
      <div className="lcd-screen p-4 rounded-xl mb-5 select-none transition-all duration-300">
        <div className="font-mono text-sm leading-6 tracking-wider font-semibold">
          <div className="truncate">{lcdState.lcd_line1 || ' '}</div>
          <div className="truncate">{lcdState.lcd_line2 || ' '}</div>
          <div className="truncate">{lcdState.lcd_line3 || ' '}</div>
          <div className="truncate">{lcdState.lcd_line4 || ' '}</div>
        </div>
      </div>

      {/* Cụm đèn LED và Còi Buzzer */}
      <div className="grid grid-cols-3 gap-3 bg-slate-950 p-4 rounded-xl border border-slate-800">
        {/* LED Xanh */}
        <div className="flex flex-col items-center gap-2">
          <div className={`w-6 h-6 rounded-full transition-all duration-300 ${lcdState.led_color === 'green' ? 'led-glow-green' : 'led-off'}`} />
          <span className="text-[11px] font-semibold text-slate-400">LED XANH</span>
        </div>

        {/* LED Đỏ */}
        <div className="flex flex-col items-center gap-2">
          <div className={`w-6 h-6 rounded-full transition-all duration-300 ${lcdState.led_color === 'red' ? 'led-glow-red' : 'led-off'}`} />
          <span className="text-[11px] font-semibold text-slate-400">LED ĐỎ</span>
        </div>

        {/* Còi Buzzer */}
        <div className="flex flex-col items-center gap-2">
          <div className={`w-6 h-6 rounded-full flex items-center justify-center transition-all ${
            lcdState.buzzer_action !== 'none' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/50' : 'bg-slate-800 text-slate-500'
          }`}>
            <Volume2 className="w-3.5 h-3.5" />
          </div>
          <span className="text-[11px] font-semibold text-slate-400 uppercase">
            {lcdState.buzzer_action === 'short_beep' ? 'BEEP (1x)' : lcdState.buzzer_action === 'error_beep' ? 'BEEP (2x)' : 'BUZZER'}
          </span>
        </div>
      </div>
    </div>
  );
}
