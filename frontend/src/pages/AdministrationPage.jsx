import { useEffect, useState } from 'react';
import api from '../services/api';
import { extractErrorMessage } from '../utils/errorMapper';

const blank = { username: '', full_name: '', email: '', password: '', is_active: true };
const fieldStyle = 'rounded-lg border border-slate-300 px-3 py-2';
const actions = {
  lecturer_created: 'Tạo tài khoản giảng viên',
  lecturer_updated: 'Cập nhật tài khoản giảng viên',
  attendance_adjusted: 'Điều chỉnh điểm danh',
  ai_configuration_changed: 'Đổi cấu hình AI',
  debug_configuration_changed: 'Đổi cấu hình ảnh debug',
  debug_images_deleted: 'Xóa ảnh debug',
};

export default function AdministrationPage({ logsOnly = false }) {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const path = logsOnly ? '/administration/audit-logs' : '/administration/lecturers';

  useEffect(() => {
    let active = true;
    api.get(path).then(({ data }) => {
      if (active) setRows(data);
    }).catch((err) => {
      if (active) setError(extractErrorMessage(err, 'Không tải được dữ liệu.'));
    });
    return () => { active = false; };
  }, [path]);

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      if (form.id) {
        const { full_name, email, password, is_active } = form;
        await api.patch(`${path}/${form.id}`, { full_name, email, is_active, ...(password ? { password } : {}) });
      } else {
        const { username, full_name, email, password } = form;
        await api.post(path, { username, full_name, email, password });
      }
      setForm(null);
      setRows((await api.get(path)).data);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không lưu được tài khoản.'));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap justify-between gap-3">
        <h1 className="text-2xl font-bold">{logsOnly ? 'Nhật ký hệ thống' : 'Tài khoản giảng viên'}</h1>
        {!logsOnly && <button className="rounded-lg bg-blue-600 px-4 py-2 text-white" onClick={() => setForm(blank)}>Thêm giảng viên</button>}
      </div>
      {error && <p role="alert" className="text-rose-700">{error}</p>}
      {!logsOnly && form && (
        <form onSubmit={save} className="grid gap-3 rounded-xl border bg-white p-4 sm:grid-cols-2">
          {[
            ['username', 'Tên đăng nhập', 'text'], ['full_name', 'Họ tên', 'text'],
            ['email', 'Email', 'email'], ['password', form.id ? 'Mật khẩu mới (tùy chọn)' : 'Mật khẩu', 'password'],
          ].map(([key, label, type]) => (
            <label key={key} className="grid gap-1 text-sm">{label}
              <input className={fieldStyle} type={type} value={form[key]} minLength={key === 'password' ? 8 : undefined}
                required={key !== 'password' || !form.id} disabled={key === 'username' && !!form.id}
                onChange={(event) => setForm({ ...form, [key]: event.target.value })} />
            </label>
          ))}
          {!!form.id && <label><input type="checkbox" checked={form.is_active}
            onChange={(event) => setForm({ ...form, is_active: event.target.checked })} /> Đang hoạt động</label>}
          <div className="flex gap-3">
            <button type="submit" disabled={saving} className="rounded-lg bg-blue-600 px-4 py-2 text-white">{saving ? 'Đang lưu…' : 'Lưu'}</button>
            <button type="button" onClick={() => setForm(null)}>Hủy</button>
          </div>
        </form>
      )}
      {!rows && !error && <p>Đang tải…</p>}
      {rows?.length === 0 && <p>{logsOnly ? 'Chưa có nhật ký.' : 'Chưa có tài khoản giảng viên.'}</p>}
      <ul className="divide-y rounded-xl border bg-white">
        {rows?.map((row) => <li key={row.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
          {logsOnly ? <div>
            <b>{actions[row.action] || row.action}</b>
            <p className="text-sm text-slate-500">{row.actor} · {new Date(row.created_at).toLocaleString('vi-VN')}</p>
            <details className="text-sm"><summary>Chi tiết</summary><pre className="whitespace-pre-wrap break-all">{JSON.stringify(row.details, null, 2)}</pre></details>
          </div> : <>
            <div><b>{row.full_name}</b><p className="text-sm text-slate-500">{row.username} · {row.email}</p></div>
            <span>{row.is_active ? 'Đang hoạt động' : 'Đã vô hiệu hóa'}</span>
            <button className="text-blue-700" onClick={() => setForm({ ...row, password: '' })}>Chỉnh sửa</button>
          </>}
        </li>)}
      </ul>
    </section>
  );
}
