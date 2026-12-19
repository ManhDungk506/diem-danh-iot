import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { deviceService } from '../services/deviceService';
import { sessionService } from '../services/sessionService';
import { extractErrorMessage } from '../utils/errorMapper';

const labels = { pending: 'Chưa mở', active: 'Đang mở', expired: 'Đã hết thời gian', closed: 'Đã đóng', cancelled: 'Đã hủy' };

function localInput(date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export default function SessionsPage() {
  const [rows, setRows] = useState(null);
  const [courses, setCourses] = useState([]);
  const [devices, setDevices] = useState([]);
  const [courseFilter, setCourseFilter] = useState('');
  const [dateFilter, setDateFilter] = useState('');
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const loadRows = useCallback(async () => {
    try {
      const { data } = await sessionService.getSessions({ course_id: courseFilter || undefined, session_date: dateFilter || undefined });
      setRows(data);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tải được buổi học.'));
    }
  }, [courseFilter, dateFilter]);

  useEffect(() => { loadRows(); }, [loadRows]);
  useEffect(() => {
    Promise.all([sessionService.getCourses(), deviceService.getDevices({ hardware_only: true })]).then(([courseResponse, deviceResponse]) => {
      setCourses(courseResponse.data);
      setDevices(deviceResponse.data);
    }).catch((err) => setError(extractErrorMessage(err, 'Không tải được học phần hoặc thiết bị.')));
  }, []);

  function openForm(previous) {
    const start = previous ? new Date(new Date(previous.start_time).getTime() + 7 * 86400000) : new Date();
    const duration = previous ? new Date(previous.end_time) - new Date(previous.start_time) : 120 * 60000;
    setDraft({
      course_id: previous?.course_id || courseFilter || '',
      device_id: previous?.device_id || '',
      start_time: localInput(start),
      end_time: localInput(new Date(start.getTime() + duration)),
      late_after_minutes: previous?.late_after_minutes ?? 15,
    });
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await sessionService.createSession({
        ...draft, course_id: Number(draft.course_id), device_id: draft.device_id ? Number(draft.device_id) : null,
        late_after_minutes: Number(draft.late_after_minutes), status: 'pending',
      });
      setDraft(null);
      await loadRows();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không tạo được buổi học.'));
    } finally {
      setBusy(false);
    }
  }

  async function changeStatus(id, status) {
    setBusy(true);
    setError('');
    try {
      await sessionService.updateStatus(id, status);
      await loadRows();
    } catch (err) {
      setError(extractErrorMessage(err, 'Không đổi được trạng thái buổi học.'));
    } finally {
      setBusy(false);
    }
  }

  return <section className="space-y-4">
    <div className="flex flex-wrap justify-between gap-3"><h1 className="text-2xl font-bold">Quản lý buổi học</h1>
      <button className="rounded-lg bg-blue-600 px-4 py-2 text-white" onClick={() => openForm(null)}>Tạo buổi học</button></div>
    {error && <p role="alert" className="text-rose-700">{error}</p>}
    {draft && <form className="grid gap-3 rounded-xl border bg-white p-4 sm:grid-cols-2" onSubmit={save}>
      <label className="grid gap-1">Lớp học phần<select className="rounded border p-2" required value={draft.course_id}
        onChange={(e) => setDraft({ ...draft, course_id: e.target.value })}>
        <option value="">Chọn lớp học phần</option>{courses.filter((course) => course.status === 'active').map((course) =>
          <option key={course.id} value={course.id}>{course.course_code} · {course.subject_name} · {course.lecturer_name} · {course.enrolled_count} SV</option>)}
      </select></label>
      <label className="grid gap-1">Thiết bị<select className="rounded border p-2" value={draft.device_id}
        onChange={(e) => setDraft({ ...draft, device_id: e.target.value })}>
        <option value="">Chưa gán</option>{devices.filter((device) => device.status !== 'disabled').map((device) =>
          <option key={device.id} value={device.id}>{device.device_name} · {device.is_actually_online ? 'Trực tuyến' : 'Ngoại tuyến'}</option>)}
      </select></label>
      {[[ 'start_time','Bắt đầu', 'datetime-local' ], [ 'end_time','Kết thúc', 'datetime-local' ],
        [ 'late_after_minutes', 'Tính đi muộn sau (phút)', 'number' ]].map(([field,label,type]) =>
        <label key={field} className="grid gap-1">{label}<input className="rounded border p-2" type={type}
          min={type === 'number' ? 0 : undefined} max={type === 'number' ? 240 : undefined} required value={draft[field]}
          onChange={(e) => setDraft({ ...draft, [field]: e.target.value })} /></label>)}
      <div className="flex items-end gap-4"><button disabled={busy} className="text-blue-700">Lưu buổi học</button>
        <button type="button" onClick={() => setDraft(null)}>Hủy</button></div>
    </form>}
    <div className="flex flex-wrap gap-4">
      <label>Lớp học phần <select className="rounded border p-2" value={courseFilter} onChange={(e) => setCourseFilter(e.target.value)}>
        <option value="">Tất cả</option>{courses.map((course) => <option key={course.id} value={course.id}>{course.course_code}</option>)}
      </select></label>
      <label>Ngày <input className="rounded border p-2" type="date" value={dateFilter} onChange={(e) => setDateFilter(e.target.value)} /></label>
      <button onClick={loadRows} className="text-blue-700">Làm mới</button>
    </div>
    {!rows && !error && <p>Đang tải…</p>}
    {rows?.length === 0 && <p>Không có buổi học phù hợp.</p>}
    <div className="overflow-x-auto rounded-xl border bg-white">
      <table className="w-full min-w-[700px] text-left text-sm">
        <thead><tr>{['Buổi học', 'Thời gian', 'Sĩ số', 'Thiết bị', 'Trạng thái', 'Thao tác'].map((heading) => <th key={heading} className="p-3">{heading}</th>)}</tr></thead>
        <tbody>{rows?.map((item) => <tr key={item.id} className="border-t">
          <td className="p-3"><b>{item.course_code || item.subject_name}</b><div>{item.session_code}</div></td>
          <td className="p-3">{new Date(item.start_time).toLocaleString('vi-VN')} – {new Date(item.end_time).toLocaleTimeString('vi-VN')}</td>
          <td className="p-3">{item.total_students}</td><td className="p-3">{item.device_code || '—'}</td>
          <td className="p-3">{labels[item.effective_status] || labels[item.status]}</td>
          <td className="p-3"><div className="flex flex-wrap gap-2 text-blue-700">
            {item.status === 'pending' && <><button disabled={busy} onClick={() => changeStatus(item.id, 'active')}>Mở</button>
              <button disabled={busy} onClick={() => changeStatus(item.id, 'cancelled')}>Hủy buổi</button></>}
            {item.status === 'active' && <button disabled={busy} onClick={() => changeStatus(item.id, 'closed')}>Đóng</button>}
            {item.course_id && <button onClick={() => openForm(item)}>Tạo buổi tiếp theo</button>}
            <Link to={`/session-attendance?session=${item.id}`}>Kết quả</Link>
          </div></td>
        </tr>)}</tbody>
      </table>
    </div>
  </section>;
}
