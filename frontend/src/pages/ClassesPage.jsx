import { useState, useEffect } from 'react';
import { BookOpen, Pencil, Plus, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import ManagementDialog from '../components/ManagementDialog';
import { authService } from '../services/authService';
import { sessionService } from '../services/sessionService';
import { addDays, courseWeeks, days, errorText, formatDate, monday, semesterLabel, semesterNow, today } from '../services/scheduleUtils';

function terms(rows) {
  const year = Number(semesterNow().slice(0, 4));
  const values = [year - 1, year, year + 1].flatMap(y => [1, 2, 3].map(t => y + '-' + t));
  return [...new Set([...values, ...rows.map(r => r.semester)])].sort();
}

function weekText(value) {
  const start = monday(value);
  const year = addDays(start, 3).slice(0, 4);
  const number = 1 + Math.round((Date.parse(start) - Date.parse(monday(year + '-01-04'))) / 604800000);
  return 'Tuần ' + number + ' · ' + formatDate(start);
}

export default function ClassesPage() {
  const admin = authService.getCurrentUser()?.role === 'admin';
  const [rows, setRows] = useState([]);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [lecturers, setLecturers] = useState([]);
  const [term, setTerm] = useState(semesterNow);
  const [search, setSearch] = useState('');
  const [form, setForm] = useState(null);
  const [removal, setRemoval] = useState(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let current = true;
    async function load() {
      try {
        const [schedule, groups, catalog] = await Promise.all([
          sessionService.getSchedules(),
          admin && sessionService.getClasses(),
          admin && sessionService.getSubjects(),
        ]);
        if (!current) return;
        setRows(schedule.data.schedules);
        if (admin) {
          setLecturers(schedule.data.lecturers);
          setClasses(groups.data);
          setSubjects(catalog.data);
        }
      } catch (err) { if (current) setError(errorText(err)); }
      finally { if (current) setLoading(false); }
    }
    load();
    return () => { current = false; };
  }, [admin, revision]);

  function edit(row, subject) {
    setError('');
    setNotice('');
    setForm(row || {
      subject_code: subject?.subject_code || '', subject_name: subject?.subject_name || '', class_id: '', lecturer_id: '', semester: term || semesterNow(),
      first_week: monday(today()), last_week: monday(today()),
      weekday: (new Date(today()).getUTCDay() + 6) % 7, start_at: '07:00', end_at: '09:00',
    });
  }

  function askRemove(item, fromSchedule = false) {
    const schedule = fromSchedule ? item : null;
    const subjectId = fromSchedule ? item.subject_id : item.id;
    if (!subjectId) {
      setError('Thiếu thông tin môn học. Hãy tải lại danh sách.');
      return;
    }
    const count = rows.filter(row => row.subject_id === subjectId).length;
    setError('');
    setNotice('');
    setRemoval({ subjectId, schedule, count, code: item.subject_code, name: item.subject_name,
      single: !!schedule && count > 1 });
  }

  function cancelRemove() {
    if (busy) return;
    setRemoval(null);
    setError('');
  }

  async function remove() {
    const { single, subjectId, schedule, code } = removal;
    setBusy(true);
    setError('');
    try {
      const { data } = single ? await sessionService.deleteSchedule(schedule.id) : await sessionService.deleteSubject(subjectId);
      setRows(prev => prev.filter(row => single ? row.id !== schedule.id : row.subject_id !== subjectId));
      if (!single) setSubjects(prev => prev.filter(subject => subject.id !== subjectId));
      const message = single ? `Đã xóa lịch ${code} của lớp ${schedule.class_code}.` : `Đã xóa môn ${code} khỏi danh mục.`;
      setNotice(message + (data.deleted_sessions ? ` Đã hủy ${data.deleted_sessions} buổi học.` : ''));
      setRemoval(null);
      setRevision(n => n + 1);
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }

  function change(event) {
    const { name, value } = event.target;
    const next = { ...form, [name]: value };
    if (name === 'subject_code') {
      const known = subjects.find(s => s.subject_code === value.trim().toUpperCase());
      if (known) next.subject_name = known.subject_name;
    }
    setError('');
    setForm(next);
  }

  const weeks = courseWeeks(form?.first_week, form?.last_week);

  async function save(event) {
    event.preventDefault();
    if (!weeks || weeks.error) return;
    setBusy(true);
    setError('');
    try {
      await sessionService.saveSchedule({ ...form, first_week: weeks.firstWeek, last_week: weeks.lastWeek });
      setTerm(form.semester);
      setSearch('');
      setForm(null);
      setRevision(n => n + 1);
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }

  const termOptions = terms(rows).map(t => <option key={t} value={t}>{semesterLabel(t)}</option>);
  const filtered = rows.filter(row => (!term || row.semester === term) &&
    [row.subject_code, row.subject_name, row.class_code, row.class_name].join(' ').toLowerCase().includes(search.trim().toLowerCase()));
  const available = subjects.filter(subject =>
    !rows.some(r => r.subject_code === subject.subject_code && (!term || r.semester === term)) &&
    (subject.subject_code + ' ' + subject.subject_name).toLowerCase().includes(search.trim().toLowerCase()));
  const field = name => ({ name, value: form[name], onChange: change, className: 'control', required: true });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-2xl font-bold">{admin ? 'Quản lý môn học' : 'Môn học của tôi'}</h2>
          <p className="text-sm mt-1 text-slate-500">
            {admin ? 'Mỗi dòng là lịch học hằng tuần của một lớp và giảng viên.' : 'Chọn tuần học để xem các buổi dạy được phân công.'}
          </p>
        </div>
        {admin && <button className="btn primary" disabled={loading} onClick={() => edit()}><Plus size={17}/>Thêm môn học</button>}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <input className="control max-w-lg" type="search" placeholder="Tìm theo mã môn, tên môn hoặc lớp"
          value={search} onChange={e => setSearch(e.target.value)}/>
        <select className="control w-auto" aria-label="Lọc theo học kỳ" value={term} onChange={e => setTerm(e.target.value)}>
          <option value="">Tất cả học kỳ</option>{termOptions}
        </select>
      </div>
      {error && !form && !removal && <p className="error">{error}</p>}
      {notice && <p role="status" className="text-sm text-emerald-800">{notice}</p>}
      <div className="panel overflow-x-auto">
        <table className="data-table">
          <thead><tr><th>Học phần</th><th>Lớp / Giảng viên</th><th>Tuần học</th><th>Thứ / Giờ học</th>{admin && <th>Thao tác</th>}</tr></thead>
          <tbody>{filtered.map(r => <tr key={r.id}>
            <td><p className="text-xs text-blue-700 font-bold">{r.subject_code}</p>
              <p className="font-semibold mt-1">{r.subject_name}</p>
              <p className="text-xs mt-1 text-slate-500">{semesterLabel(r.semester)}</p></td>
            <td><p className="font-semibold" title={r.class_name}>{r.class_code}</p>{r.lecturer_name}</td>
            <td className="whitespace-nowrap text-xs leading-6">
              <Link className="text-blue-700 hover:underline" to={'/sessions?week=' + r.first_week}>{weekText(r.first_week)}</Link>
              {r.first_week !== r.last_week && <p>đến {weekText(r.last_week).toLowerCase()}</p>}
            </td>
            <td className="whitespace-nowrap"><p>{days[r.weekday]}</p>{r.start_at} – {r.end_at}</td>
            {admin && <td><div className="flex gap-2">
              <button className="btn" onClick={() => edit(r)}><Pencil size={14}/>Sửa</button>
              <button className="btn text-rose-700 hover:bg-rose-50" onClick={() => askRemove(r, true)}
                aria-label={`Xóa môn ${r.subject_code} lớp ${r.class_code}`}><Trash2 size={14}/>Xóa</button>
            </div></td>}
          </tr>)}</tbody>
        </table>
        {!filtered.length && <div className="p-10 text-center text-slate-500 text-sm">
          <BookOpen className="mx-auto mb-3 text-slate-400"/>
          {loading ? 'Đang tải…' : 'Chưa có lịch học phù hợp. Hãy thử chọn học kỳ khác.'}
        </div>}
      </div>
      {admin && available.length > 0 && <section className="panel p-5">
        <h3 className="font-semibold mb-3">Môn chưa xếp lịch {term && 'trong học kỳ này'}</h3>
        <div className="divide-y divide-slate-100">
          {available.map(subject => (
            <div key={subject.id} className="flex flex-wrap items-center gap-2 py-2 text-sm">
              <span className="mr-auto"><strong className="text-blue-700 mr-2">{subject.subject_code}</strong>{subject.subject_name}</span>
              <button className="btn shrink-0" onClick={() => edit(null, subject)}>Xếp lịch</button>
              <button className="btn text-rose-700 hover:bg-rose-50" onClick={() => askRemove(subject)}
                aria-label={`Xóa môn ${subject.subject_code}`}><Trash2 size={14}/>Xóa môn</button>
            </div>
          ))}
        </div>
      </section>}
      {admin && removal && <ManagementDialog title="Xóa môn học" onClose={cancelRemove}>
        <div className="space-y-4 text-sm">
          <p className="font-semibold">{removal.code} · {removal.name}</p>
          <fieldset className="space-y-2" disabled={busy}>
            {removal.schedule && <label className="flex items-start gap-2 border border-slate-200 rounded-xl p-3 cursor-pointer">
              <input type="radio" name="scope" className="mt-1" checked={removal.single}
                onChange={() => setRemoval({ ...removal, single: true })}/>
              <span>Chỉ xóa lịch lớp <strong>{removal.schedule.class_code}</strong> · {semesterLabel(removal.schedule.semester)}
                <span className="block text-xs mt-1 text-slate-500">{days[removal.schedule.weekday]} · {removal.schedule.start_at} – {removal.schedule.end_at} · Giữ môn trong danh mục</span>
              </span>
            </label>}
            <label className="flex items-start gap-2 border border-slate-200 rounded-xl p-3">
              {removal.schedule && <input type="radio" name="scope" className="mt-1" checked={!removal.single}
                onChange={() => setRemoval({ ...removal, single: false })}/>}
              <span>Xóa môn khỏi danh mục và hủy các buổi chưa bắt đầu của <strong>tất cả lớp, mọi học kỳ</strong>.
                <span className="block text-xs mt-1 text-slate-500">Có {removal.count} lịch học hằng tuần, bao gồm cả lịch ngoài bộ lọc hiện tại.</span>
              </span>
            </label>
          </fieldset>
          <p className="rounded-xl bg-amber-50 text-amber-900 p-3">Chỉ hủy các buổi chưa bắt đầu và chưa mở điểm danh. Các buổi đã diễn ra và lịch sử điểm danh được giữ nguyên.</p>
          {error && <p role="alert" className="error">{error}</p>}
          <div className="flex justify-end gap-2">
            <button className="btn" disabled={busy} onClick={cancelRemove}>Hủy</button>
            <button className="btn bg-rose-600 text-white hover:bg-rose-700" disabled={busy} onClick={remove}>
              <Trash2 size={15}/>{busy ? 'Đang xóa…' : removal.single ? 'Xóa lịch này' : 'Xóa môn học'}
            </button>
          </div>
        </div>
      </ManagementDialog>}
      {admin && form && <ManagementDialog title={form.id ? 'Sửa học phần' : 'Thêm môn học'} onClose={() => { setForm(null); setError(''); }}>
        <form onSubmit={save} className="grid gap-4">
          <div className="grid grid-cols-2 gap-3">
            <label className="field">Học kỳ<select {...field('semester')}>{termOptions}</select></label>
            <label className="field">Mã môn học<input {...field('subject_code')} maxLength={30} list="subjects" placeholder="Chọn hoặc nhập mã"/></label>
            <datalist id="subjects">{subjects.map(s => <option key={s.id} value={s.subject_code}>{s.subject_name}</option>)}</datalist>
          </div>
          <label className="field">Tên môn học<input {...field('subject_name')} maxLength={150}/></label>
          <label className="field">Lớp<select {...field('class_id')} disabled={!!form.id}>
            <option value="">Chọn lớp</option>
            {classes.map(c => <option key={c.id} value={c.id}>{c.class_code} · {c.class_name}</option>)}
          </select></label>
          <label className="field">Giảng viên<select {...field('lecturer_id')}>
            <option value="">Chọn giảng viên</option>
            {lecturers.map(l => <option key={l.id} value={l.id}>{l.full_name}</option>)}
          </select></label>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="field">Tuần đầu<input type="date" {...field('first_week')}/></label>
            <label className="field">Tuần cuối<input type="date" {...field('last_week')}/></label>
            <p className="sm:col-span-2 text-xs text-slate-500">Chọn ngày bất kỳ trong mỗi tuần. Tuần học tính từ thứ Hai đến Chủ nhật.</p>
            {weeks?.error && <p className="sm:col-span-2 error" role="alert">{weeks.error}</p>}
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            <label className="field">Ngày học<select {...field('weekday')}>
              {days.map((d, i) => <option key={d} value={i}>{d}</option>)}
            </select></label>
            <label className="field">Bắt đầu<input type="time" {...field('start_at')}/></label>
            <label className="field">Kết thúc<input type="time" {...field('end_at')}/></label>
          </div>
          {weeks && !weeks.error && <p className="text-xs bg-blue-50 p-3 text-blue-800 rounded-lg" aria-live="polite">
            {days[form.weekday]} {weeks.firstWeek === weeks.lastWeek
              ? formatDate(addDays(weeks.firstWeek, Number(form.weekday)))
              : `hằng tuần từ ${formatDate(addDays(weeks.firstWeek, Number(form.weekday)))} đến ${formatDate(addDays(weeks.lastWeek, Number(form.weekday)))}`}
            {' · '}{form.start_at} – {form.end_at} · Giờ Việt Nam
          </p>}
          {form.id && <p className="text-xs text-slate-600">Giữ nguyên buổi đã bắt đầu hoặc đã mở điểm danh. Đổi tên khi giữ mã sẽ cập nhật tên môn cho tất cả các lớp dùng mã đó.</p>}
          {error && <p className="error">{error}</p>}
          <button className="btn primary" disabled={busy || !weeks || !!weeks.error}>{busy ? 'Đang lưu…' : 'Lưu lịch học'}</button>
        </form>
      </ManagementDialog>}
    </div>
  );
}
