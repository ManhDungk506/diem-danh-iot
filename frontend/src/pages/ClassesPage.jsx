import { useState, useEffect } from 'react';
import { BookOpen, Pencil, Plus } from 'lucide-react';
import { Link } from 'react-router-dom';
import ManagementDialog from '../components/ManagementDialog';
import { sessionService } from '../services/sessionService';
import { addDays, days, errorText, formatDate, monday, semesterLabel, semesterNow, today } from '../services/scheduleUtils';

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
  const [rows, setRows] = useState([]);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [lecturers, setLecturers] = useState([]);
  const [term, setTerm] = useState(semesterNow);
  const [search, setSearch] = useState('');
  const [form, setForm] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let current = true;
    async function load() {
      try {
        const [schedule, groups, catalog] = await Promise.all([
          sessionService.getSchedules(), sessionService.getClasses(), sessionService.getSubjects(),
        ]);
        if (!current) return;
        setRows(schedule.data.schedules);
        setLecturers(schedule.data.lecturers);
        setClasses(groups.data);
        setSubjects(catalog.data);
      } catch (err) { if (current) setError(errorText(err)); }
      finally { if (current) setLoading(false); }
    }
    load();
    return () => { current = false; };
  }, [revision]);

  function edit(row, subject) {
    setError('');
    setForm(row || {
      subject_code: subject?.subject_code || '', subject_name: subject?.subject_name || '', class_id: '', lecturer_id: '', semester: term || semesterNow(),
      first_week: monday(today()), last_week: monday(today()),
      weekday: (new Date(today()).getUTCDay() + 6) % 7, start_at: '07:00', end_at: '09:00',
    });
  }

  function change(event) {
    const { name, value } = event.target;
    const next = { ...form, [name]: value };
    if (name === 'subject_code') {
      const known = subjects.find(s => s.subject_code === value.trim().toUpperCase());
      if (known) next.subject_name = known.subject_name;
    }
    if ((name === 'first_week' || name === 'last_week') && value) {
      next[name] = monday(value);
      if (next.last_week < next.first_week) next.last_week = next.first_week;
    }
    setForm(next);
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await sessionService.saveSchedule(form);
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
          <h2 className="text-2xl font-bold">Quản lý môn học</h2>
          <p className="text-sm mt-1 text-slate-500">Mỗi dòng là lịch học hằng tuần của một lớp và giảng viên.</p>
        </div>
        <button className="btn primary" disabled={loading} onClick={() => edit()}><Plus size={17}/>Thêm môn học</button>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <input className="control max-w-lg" type="search" placeholder="Tìm theo mã môn, tên môn hoặc lớp"
          value={search} onChange={e => setSearch(e.target.value)}/>
        <select className="control w-auto" aria-label="Lọc theo học kỳ" value={term} onChange={e => setTerm(e.target.value)}>
          <option value="">Tất cả học kỳ</option>{termOptions}
        </select>
      </div>
      {error && !form && <p className="error">{error}</p>}
      <div className="panel overflow-x-auto">
        <table className="data-table">
          <thead><tr><th>Học phần</th><th>Lớp / Giảng viên</th><th>Tuần học</th><th>Thứ / Giờ học</th><th>Thao tác</th></tr></thead>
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
            <td><button className="btn" onClick={() => edit(r)}><Pencil size={14}/>Sửa</button></td>
          </tr>)}</tbody>
        </table>
        {!filtered.length && <div className="p-10 text-center text-slate-500 text-sm">
          <BookOpen className="mx-auto mb-3 text-slate-400"/>
          {loading ? 'Đang tải…' : 'Chưa có lịch học phù hợp. Chọn học kỳ khác hoặc thêm môn học.'}
        </div>}
      </div>
      {available.length > 0 && <section className="panel p-5">
        <h3 className="font-semibold mb-3">Môn chưa xếp lịch {term && 'trong học kỳ này'}</h3>
        <div className="divide-y divide-slate-100">
          {available.map(subject => (
            <div key={subject.id} className="flex justify-between items-center gap-2 py-2 text-sm">
              <span><strong className="text-blue-700 mr-2">{subject.subject_code}</strong>{subject.subject_name}</span>
              <button className="btn shrink-0" onClick={() => edit(null, subject)}>Xếp lịch</button>
            </div>
          ))}
        </div>
      </section>}
      {form && <ManagementDialog title={form.id ? 'Sửa học phần' : 'Thêm môn học'} onClose={() => { setForm(null); setError(''); }}>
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
          <div className="grid grid-cols-2 gap-3">
            <label className="field">Tuần đầu (thứ Hai)<input type="date" {...field('first_week')}/></label>
            <label className="field">Tuần cuối (thứ Hai)<input type="date" min={form.first_week} {...field('last_week')}/></label>
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            <label className="field">Ngày học<select {...field('weekday')}>
              {days.map((d, i) => <option key={d} value={i}>{d}</option>)}
            </select></label>
            <label className="field">Bắt đầu<input type="time" {...field('start_at')}/></label>
            <label className="field">Kết thúc<input type="time" {...field('end_at')}/></label>
          </div>
          {form.first_week && form.last_week && <p className="text-xs bg-blue-50 p-3 text-blue-800 rounded-lg">
            {days[form.weekday]} hằng tuần từ {formatDate(addDays(form.first_week, Number(form.weekday)))} đến {formatDate(addDays(form.last_week, Number(form.weekday)))} · Giờ Việt Nam
          </p>}
          {form.id && <p className="text-xs text-slate-600">Giữ nguyên buổi đã bắt đầu hoặc đã mở điểm danh. Đổi tên khi giữ mã sẽ cập nhật tên môn cho tất cả các lớp dùng mã đó.</p>}
          {error && <p className="error">{error}</p>}
          <button className="btn primary" disabled={busy}>{busy ? 'Đang lưu…' : 'Lưu lịch học'}</button>
        </form>
      </ManagementDialog>}
    </div>
  );
}
