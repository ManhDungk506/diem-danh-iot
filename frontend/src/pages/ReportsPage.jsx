import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { attendanceService } from '../services/attendanceService';
import { reportService } from '../services/reportService';
import { sessionService } from '../services/sessionService';
import { studentService } from '../services/studentService';
import { extractErrorMessage } from '../utils/errorMapper';

const emptyFilters = { subject_id: '', course_id: '', session_id: '', student_id: '', date_from: '', date_to: '' };
const labels = { present: 'Đúng giờ', late: 'Đi muộn', absent: 'Vắng mặt', excused: 'Có phép' };

export default function ReportsPage() {
  const [filters, setFilters] = useState(emptyFilters);
  const [applied, setApplied] = useState(emptyFilters);
  const [sessions, setSessions] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [courses, setCourses] = useState([]);
  const [students, setStudents] = useState([]);
  const [records, setRecords] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([sessionService.getSubjects(), sessionService.getCourses(), sessionService.getSessions(),
      studentService.getStudents({ limit: 500 })]).then(([sub, course, session, student]) => {
      setSubjects(sub.data);
      setCourses(course.data);
      setSessions(session.data);
      setStudents(student.data);
    }).catch(showError);
  }, []);

  useEffect(() => {
    let active = true;
    attendanceService.getRecords({ ...Object.fromEntries(Object.entries(applied).filter(([, value]) => value !== '')), limit: 500 })
      .then(({ data }) => { if (active) setRecords(data); })
      .catch((err) => { if (active) showError(err); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [applied]);

  function showError(err) { setError(extractErrorMessage(err, 'Không tải được báo cáo.')); }

  return <section className="space-y-4">
    <div className="flex flex-wrap justify-between gap-3">
      <h1 className="text-2xl font-bold">Báo cáo điểm danh</h1>
      <button type="button" className="rounded-lg bg-emerald-700 px-4 py-2 text-white"
        onClick={() => reportService.download(reportService.getExportUrl(applied)).catch(showError)}>Xuất CSV</button>
    </div>
    <form className="grid gap-3 rounded-xl border bg-white p-4 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(event) => {
      event.preventDefault();
      setLoading(true); setError(''); setApplied({ ...filters });
    }}>
      {[
        ['subject_id', 'Môn học', subjects, 'subject_name'], ['course_id', 'Lớp học phần', courses, 'course_code'],
        ['session_id', 'Buổi học', sessions, 'session_code'], ['student_id', 'Sinh viên', students, 'full_name'],
      ].map(([field, label, values, key]) => <label key={field} className="grid gap-1 text-sm">
        {label}<select className="rounded border p-2" value={filters[field]} onChange={(e) => setFilters({ ...filters, [field]: e.target.value })}>
          <option value="">Tất cả</option>{values.map((value) => <option key={value.id} value={value.id}>{value[key]}{value.mssv ? ` · ${value.mssv}` : ''}</option>)}
        </select></label>)}
      {[['date_from', 'Từ ngày'], ['date_to', 'Đến ngày']].map(([field,label]) => <label key={field} className="grid gap-1 text-sm">
        {label}<input type="date" className="rounded border p-2" value={filters[field]} onChange={(e) => setFilters({ ...filters, [field]: e.target.value })} />
      </label>)}
      <button className="self-end rounded bg-blue-600 p-2 text-white">Lọc báo cáo</button>
    </form>
    {error && <p role="alert" className="text-rose-700">{error}</p>}
    {loading && <p role="status">Đang tải báo cáo…</p>}
    {!loading && records?.length === 0 && <p>Không có bản ghi phù hợp với bộ lọc.</p>}
    {applied.session_id && <Link className="text-sm text-blue-700" to={`/session-attendance?session=${applied.session_id}`}>Xem bảng điểm danh đầy đủ của buổi học</Link>}
    {!!records?.length && <div className="overflow-x-auto rounded-xl border bg-white">
      <table className="w-full min-w-[600px] text-left text-sm">
        <thead><tr>{['MSSV', 'Sinh viên', 'Môn học', 'Buổi học', 'Thời gian ghi nhận', 'Kết quả'].map((label) => <th key={label} className="p-3">{label}</th>)}</tr></thead>
        <tbody>{records.map((record) => <tr key={record.id} className="border-t">
          <td className="p-3">{record.mssv}</td><td>{record.student_name}</td><td>{record.subject_name}</td>
          <td>{record.session_code}</td><td>{new Date(record.attendance_time).toLocaleString('vi-VN')}</td>
          <td>{labels[record.status] || record.status}</td>
        </tr>)}</tbody>
      </table>
      <p className="p-3 text-xs text-slate-500">Hiển thị tối đa 500 bản ghi gần nhất. Tệp CSV xuất toàn bộ kết quả phù hợp.</p>
    </div>}
  </section>;
}
