import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { sessionService } from '../services/sessionService';
import { reportService } from '../services/reportService';
import { extractErrorMessage } from '../utils/errorMapper';

const statuses = {
  present: 'Đúng giờ', late: 'Đi muộn', absent: 'Vắng mặt',
  excused: 'Có phép', not_attended: 'Chưa điểm danh',
};

export default function SessionAttendancePage() {
  const [sessions, setSessions] = useState(null);
  const [params] = useSearchParams();
  const [sessionId, setSessionId] = useState(params.get('session') || '');
  const [roster, setRoster] = useState(null);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    sessionService.getSessions().then(({ data }) => setSessions(data)).catch(showError);
  }, []);
  useEffect(() => {
    if (!sessionId) return;
    let active = true;
    sessionService.getSessionRoster(sessionId).then(({ data }) => {
      if (active) setRoster(data);
    }).catch((err) => { if (active) showError(err); });
    return () => { active = false; };
  }, [sessionId]);

  function showError(err) { setError(extractErrorMessage(err, 'Không xử lý được yêu cầu.')); }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const { data } = await sessionService.adjustAttendance(sessionId, draft.student_id, { status: draft.status, reason: draft.reason.trim() });
      setRoster(data);
      setDraft(null);
    } catch (err) {
      showError(err);
    } finally {
      setSaving(false);
    }
  }

  return <section className="space-y-4">
    <h1 className="text-2xl font-bold">Điểm danh theo buổi</h1>
    {error && <p role="alert" className="text-rose-700">{error}</p>}
    {!sessions && !error && <p>Đang tải buổi học…</p>}
    {sessions?.length === 0 && <p>Chưa có buổi học trong phạm vi được giao.</p>}
    {!!sessions?.length && <label className="block">Buổi học
      <select className="ml-2 max-w-full rounded-lg border p-2" value={sessionId} onChange={(e) => {
        setSessionId(e.target.value); setRoster(null); setDraft(null); setError('');
      }}>
        <option value="">Chọn buổi học</option>
        {sessions.map((item) => <option key={item.id} value={item.id}>{item.course_code || item.subject_name} · {item.session_code}</option>)}
      </select>
    </label>}
    {sessionId && !roster && !error && <p>Đang tải danh sách điểm danh…</p>}
    {roster && <>
      <div className="flex flex-wrap items-center gap-4 text-sm">
        <b>Sĩ số {roster.summary.total_students}</b>
        <span>Đúng giờ {roster.summary.on_time_count}</span><span>Đi muộn {roster.summary.late_count}</span>
        <span>Chưa điểm danh {roster.summary.not_attended_count}</span><span>Vắng {roster.summary.absent_count}</span>
        <span>Điều chỉnh {roster.summary.manual_count}</span>
        <button className="text-blue-700" onClick={() => reportService.download(reportService.getSessionExportUrl(sessionId)).catch(showError)}>Xuất CSV</button>
      </div>
      {draft && <form onSubmit={submit} className="grid gap-3 rounded-xl border bg-white p-4">
        <b>Điều chỉnh kết quả của {draft.full_name}</b>
        <label>Trạng thái <select className="rounded border p-2" value={draft.status} onChange={(e) => setDraft({ ...draft, status: e.target.value })}>
          {Object.entries(statuses).filter(([key]) => key !== 'not_attended').map(([key, value]) => <option key={key} value={key}>{value}</option>)}
        </select></label>
        <label>Lý do<textarea className="block w-full rounded border p-2" required maxLength={500} value={draft.reason}
          onChange={(e) => setDraft({ ...draft, reason: e.target.value })} /></label>
        <div className="flex gap-3"><button disabled={saving || !draft.reason.trim()} className="text-blue-700">Lưu điều chỉnh</button>
          <button type="button" onClick={() => setDraft(null)}>Hủy</button></div>
      </form>}
      {!roster.students.length && <p>Buổi học chưa có sinh viên trong danh sách.</p>}
      <div className="overflow-x-auto rounded-xl border bg-white"><table className="w-full text-left text-sm">
        <thead><tr><th className="p-3">MSSV</th><th>Họ tên</th><th>Kết quả</th><th>Phương thức</th><th>Thao tác</th></tr></thead>
        <tbody>{roster.students.map((student) => <tr key={student.student_id} className="border-t">
          <td className="p-3">{student.mssv}</td><td>{student.full_name}</td>
          <td>{statuses[student.attendance_status] || student.attendance_status}</td>
          <td>{student.verification_method === 'MANUAL' ? 'Điều chỉnh thủ công' : student.verification_method ? 'RFID và khuôn mặt' : '—'}</td>
          <td>{roster.session.status === 'closed' && <button className="text-blue-700" onClick={() => setDraft({
            ...student, reason: '', status: student.attendance_status === 'not_attended' ? 'absent' : student.attendance_status,
          })}>Điều chỉnh</button>}</td>
        </tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}
