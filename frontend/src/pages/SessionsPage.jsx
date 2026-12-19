import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Clock3, Square } from 'lucide-react';
import ManagementDialog from '../components/ManagementDialog';
import { sessionService } from '../services/sessionService';
import { addDays, days, errorText, formatDate, monday, today } from '../services/scheduleUtils';

const labels = { pending: 'Sắp diễn ra', active: 'Đang điểm danh', closed: 'Đã đóng' };
const colors = {
  active: 'bg-emerald-50 border-emerald-500 text-emerald-900',
  pending: 'bg-blue-50 border-blue-500 text-blue-900',
  closed: 'bg-slate-100 border-slate-300 text-slate-600',
};
const time = iso => iso.slice(11, 16);

function SessionDetail({ session, onClose, refresh }) {
  const [students, setStudents] = useState(null);
  const [error, setError] = useState('');
  const [closing, setClosing] = useState(false);
  const [warning, setWarning] = useState('');
  useEffect(() => {
    let current = true;
    async function load() {
      try {
        const res = await sessionService.getRoster(session.id);
        if (current) setStudents(res.data);
      } catch (err) { if (current) setError(errorText(err)); }
    }
    load();
    const timer = session.status === 'active' && setInterval(load, 5000);
    return () => { current = false; clearInterval(timer); };
  }, [session.id, session.status]);

  async function closeAttendance(confirm) {
    setClosing(true);
    setError('');
    try {
      await sessionService.updateStatus(session.id, 'closed', confirm);
      refresh();
      onClose();
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (detail?.error_code === 'INCOMPLETE') setWarning(detail.message);
      else setError(errorText(err));
    } finally { setClosing(false); }
  }

  const attended = students?.filter(s => s.attendance_time).length;
  return (
    <ManagementDialog title={session.subject_name} onClose={onClose}>
      <div className="space-y-4 text-sm">
        <div>
          <p className="font-semibold">{session.class_code} · {session.lecturer_name}</p>
          <p className="text-slate-500">{formatDate(session.start_time)} · {time(session.start_time)} – {time(session.end_time)}</p>
          <p className="mt-2">{labels[session.status]} · Hạn điểm danh {time(session.closes_at)}</p>
        </div>
        {error && <p className="error">{error}</p>}
        {students && <>
          <p className="font-bold text-emerald-700">{attended}/{students.length} đã điểm danh</p>
          <ul className="divide-y divide-slate-100 max-h-[35vh] overflow-y-auto">
            {students.map(s => <li key={s.id} className="py-2 flex items-center justify-between gap-2">
              <div>{s.full_name}<div className="text-slate-500 text-xs font-mono">{s.mssv}</div></div>
              {s.attendance_time ? <span className="text-emerald-700">{s.attendance_time.slice(11, 19)}</span>
                : <span className="text-amber-700 text-xs">{session.status === 'closed' ? 'Vắng' : 'Chưa điểm danh'}</span>}
            </li>)}
          </ul>
          {session.status === 'active' && (warning ? (
            <div className="rounded-xl bg-amber-50 text-amber-900 p-4 space-y-3" role="alert">
              <p>{warning} Sau khi đóng, sinh viên sẽ không thể điểm danh thêm.</p>
              <div className="flex flex-wrap gap-2">
                <button className="btn" onClick={() => setWarning('')}>Tiếp tục điểm danh</button>
                <button className="btn text-rose-700" disabled={closing} onClick={() => closeAttendance(true)}>Vẫn kết thúc</button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap justify-between gap-2">
              <Link to={'/attendance?session=' + session.id} className="btn primary">Quét thẻ</Link>
              <button className="btn text-rose-700" disabled={closing} onClick={() => closeAttendance(false)}>
                <Square size={14}/>Kết thúc điểm danh
              </button>
            </div>
          ))}
        </>}
      </div>
    </ManagementDialog>
  );
}

export default function SessionsPage() {
  const [params, setParams] = useSearchParams();
  const date = params.get('week');
  const week = monday(date && Number.isFinite(Date.parse(date)) ? date : today());
  const [sessions, setSessions] = useState([]);
  const [selected, setSelected] = useState(null);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const detail = sessions.find(s => s.id === selected);

  useEffect(() => {
    let current = true;
    async function load() {
      try {
        const res = await sessionService.getSessions({ week });
        if (current) { setSessions(res.data); setError(''); }
      } catch (err) { if (current) setError(errorText(err)); }
      finally { if (current) setLoading(false); }
    }
    load();
    const timer = setInterval(load, 5000);
    return () => { current = false; clearInterval(timer); };
  }, [week, revision]);

  const dates = days.map((_, i) => addDays(week, i));
  const slots = [...new Set(sessions.filter(s => dates.includes(s.start_time.slice(0, 10))).map(s => time(s.start_time)))].sort();
  function go(value) {
    if (!value || monday(value) === week) return;
    setLoading(true);
    setParams({ week: monday(value) });
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold">Quản lý buổi học</h2>
          <p className="text-sm mt-1 text-slate-500 flex items-center gap-2"><Clock3 size={15}/>
            Tự mở điểm danh trong 30 phút đầu buổi theo giờ Việt Nam.
          </p>
        </div>
        <Link to="/classes" className="btn">Quản lý môn học</Link>
      </div>
      <div className="panel overflow-hidden">
        <div className="flex flex-wrap justify-between items-center p-4 gap-3">
          <h3 className="font-semibold">Thời khóa biểu · {formatDate(week)} – {formatDate(dates[6])}</h3>
          <div className="flex flex-wrap gap-1.5">
            <button className="btn" aria-label="Tuần trước" onClick={() => go(addDays(week, -7))}><ChevronLeft size={16}/></button>
            <button className="btn" onClick={() => go(today())}>Tuần này</button>
            <button className="btn" aria-label="Tuần sau" onClick={() => go(addDays(week, 7))}><ChevronRight size={16}/></button>
            <input type="date" aria-label="Chọn tuần" value={week} onChange={e => go(e.target.value)} className="control w-auto"/>
          </div>
        </div>
        {error && <p className="error">{error}</p>}
        <div className="overflow-x-auto">
          <table className="w-full table-fixed min-w-[930px] text-sm">
            <thead className="bg-slate-50 text-slate-600 border-y border-slate-200">
              <tr><th className="w-16 text-xs">Bắt đầu</th>
                {dates.map((day, i) => <th key={day} className={'py-3 ' + (day === today() ? 'text-blue-700 bg-blue-50' : '')}>
                  {days[i]}<p className="font-normal text-xs">{formatDate(day).slice(0, 5)}</p>
                </th>)}
              </tr>
            </thead>
            <tbody>
              {!loading && slots.map(slot => <tr key={slot} className="border-b border-slate-100 align-top">
                <th className="pt-3 text-xs text-slate-500 font-semibold">{slot}</th>
                {dates.map(day => <td key={day} className="border-l border-slate-100 p-1 space-y-1">
                  {sessions.filter(s => s.start_time.startsWith(day + 'T' + slot)).map(s => (
                    <button key={s.id} onClick={() => setSelected(s.id)}
                      className={'block w-full rounded-lg border-l-3 text-xs text-left p-2 space-y-1 cursor-pointer hover:ring-2 hover:ring-blue-400 break-words ' + colors[s.status]}>
                      <span className="block font-semibold">{slot} – {time(s.end_time)}</span>
                      <strong className="block text-sm">{s.subject_name}</strong>
                      <span className="block">{s.class_code || s.subject_code}</span>
                      <span className="block">{s.lecturer_name}</span>
                      <span className="block pt-1 font-semibold">{labels[s.status]}</span>
                      <span className="block">{s.attended_count}/{s.total_students} sinh viên</span>
                    </button>
                  ))}
                </td>)}
              </tr>)}
            </tbody>
          </table>
        </div>
        {(loading || slots.length === 0) && !error && <p className="py-16 text-center text-slate-500 text-sm">
          {loading ? 'Đang tải…' : 'Tuần này chưa có buổi học.'}
        </p>}
      </div>
      {detail && <SessionDetail session={detail} onClose={() => setSelected(null)} refresh={() => setRevision(n => n + 1)}/>}
    </div>
  );
}
