import { useEffect, useState } from 'react';
import { reportService } from '../services/reportService';
import { extractErrorMessage } from '../utils/errorMapper';

const fields = [
  ['esp32_blur_threshold', 'Độ nét ảnh ESP32', 5, 60, 0.1],
  ['registration_blur_threshold', 'Độ nét ảnh đăng ký', 1, 300, 0.1],
  ['min_brightness', 'Độ sáng tối thiểu', 0, 254, 1],
  ['max_brightness', 'Độ sáng tối đa', 1, 255, 1],
  ['yunet_confidence', 'Ngưỡng tin cậy YuNet', 0.01, 1, 0.01],
  ['sface_threshold', 'Ngưỡng so khớp SFace', 0.01, 1, 0.01],
  ['max_verification_attempts', 'Số lần xác minh sai trước khi khóa tạm', 1, 10, 1],
  ['retention_hours', 'Thời gian lưu ảnh debug (giờ)', 1, 72, 1],
  ['max_captures', 'Số lượt chụp debug lưu tối đa', 3, 100, 1],
];

function toForm({ ai, security }) {
  return {
    esp32_blur_threshold: ai.esp32_blur_threshold,
    registration_blur_threshold: ai.blur_threshold,
    min_brightness: ai.min_brightness,
    max_brightness: ai.max_brightness,
    yunet_confidence: ai.face_detection_confidence,
    sface_threshold: ai.face_match_threshold,
    max_verification_attempts: security.max_verification_attempts,
    retention_hours: ai.retention_hours,
    max_captures: ai.max_captures,
    ai_diagnostic_mode: ai.ai_diagnostic_mode,
    debug_esp32_capture: ai.debug_esp32_capture,
  };
}

export default function SettingsPage() {
  const [form, setForm] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    reportService.getSystemConfig().then(({ data }) => setForm(toForm(data))).catch((err) =>
      setError(extractErrorMessage(err, 'Không tải được cấu hình AI.')));
  }, []);

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const { data } = await reportService.updateSystemConfig(form);
      setForm(toForm(data));
      setNotice('Đã lưu cấu hình AI và ghi nhật ký.');
    } catch (err) {
      setError(extractErrorMessage(err, 'Không lưu được cấu hình AI.'));
    } finally {
      setSaving(false);
    }
  }

  return <section className="space-y-3">
    {error && <p role="alert" className="text-rose-700">{error}</p>}
    {notice && <p role="status" className="text-emerald-700">{notice}</p>}
    {!form && !error && <p>Đang tải cấu hình…</p>}
    {form && <form className="grid gap-4 rounded-xl border bg-white p-5 sm:grid-cols-2" onSubmit={save}>
      {fields.map(([key, label, min, max, step]) => <label key={key} className="grid gap-1 text-sm">{label}
        <input type="number" className="rounded border p-2" min={min} max={max} step={step} required value={form[key]}
          onChange={(e) => setForm({ ...form, [key]: e.target.value === '' ? '' : Number(e.target.value) })} />
      </label>)}
      {[['ai_diagnostic_mode', 'Chạy AI chẩn đoán ảnh không đạt'], ['debug_esp32_capture', 'Lưu ảnh phân tích từ ESP32']].map(([key, label]) =>
        <label key={key} className="flex items-center gap-2"><input type="checkbox" checked={form[key]}
          onChange={(e) => setForm({ ...form, [key]: e.target.checked })} />{label}</label>)}
      <div className="sm:col-span-2"><button className="rounded-lg bg-blue-600 px-4 py-2 text-white" disabled={saving}>
        {saving ? 'Đang lưu…' : 'Lưu cấu hình'}</button></div>
    </form>}
  </section>;
}
