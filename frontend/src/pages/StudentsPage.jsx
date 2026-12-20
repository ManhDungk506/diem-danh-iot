import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Camera, CreditCard, Eye, Pencil, Plus, Trash2, Users } from 'lucide-react';
import ManagementDialog from '../components/ManagementDialog';
import { CardIssueDialog, FaceUploadDialog } from '../components/StudentRegistration';
import { authService } from '../services/authService';
import { studentService } from '../services/studentService';
import { sessionService } from '../services/sessionService';
import { errorText } from '../services/scheduleUtils';

export default function StudentsPage() {
  const [params, setParams] = useSearchParams();
  const classId = Number(params.get('class'));
  const admin = authService.getCurrentUser()?.role === 'admin';
  const [classes, setClasses] = useState([]);
  const [students, setStudents] = useState([]);
  const [search, setSearch] = useState('');
  const [editing, setEditing] = useState(null);
  const [issuing, setIssuing] = useState(null);
  const [uploading, setUploading] = useState(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const selected = classes.find(c => c.id === classId);

  useEffect(() => {
    let current = true;
    async function load() {
      const { data } = await sessionService.getClasses();
      const size = data.find(c => c.id === classId)?.student_count || 0;
      const rows = classId ? await studentService.getStudents({ class_id: classId, limit: size + 1 }) : null;
      if (current) {
        setError('');
        setClasses(data);
        setStudents(rows?.data || []);
      }
    }
    load().catch(err => current && setError(errorText(err))).finally(() => current && setLoading(false));
    return () => { current = false; };
  }, [classId, revision]);

  function openClass(id) {
    setNotice('');
    setLoading(true);
    setSearch('');
    setParams(id ? { class: id } : {});
  }

  const matches = value => value.toLowerCase().includes(search.trim().toLowerCase());
  const filtered = students.filter(s => matches([s.mssv, s.full_name, s.card_uid].join(' ')));
  const close = () => { setEditing(null); setError(''); };

  async function issue(student) {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const { data } = await studentService.issueCard(student.id);
      setIssuing({ student, job: data });
    } catch (err) { setError(errorText(err)); }
    finally { setSaving(false); }
  }

  const cardIssued = useCallback(uid => {
    setNotice('Đã cấp thẻ ' + uid + ' cho ' + issuing.student.full_name + '.');
    setStudents(rows => rows.map(s => s.id === issuing.student.id ? { ...s, card_uid: uid } : s));
    setIssuing(null);
    setRevision(n => n + 1);
  }, [issuing]);

  async function save(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setSaving(true);
    setNotice('');
    try {
      if (!selected) await sessionService.createClass(data);
      else if (editing.id) await studentService.updateStudent(editing.id, data);
      else await studentService.createStudent({ ...data, class_id: classId });
      close();
      setSearch('');
      setRevision(n => n + 1);
    } catch (err) {
      setError(errorText(err));
    } finally { setSaving(false); }
  }

  async function remove(student) {
    if (!window.confirm('Xóa ' + student.full_name + ' (' + student.mssv + '), đăng ký UID, ảnh, hồ sơ khuôn mặt và lịch sử điểm danh? MSSV đã ghi trên thẻ vật lý vẫn còn.')) return;
    try {
      await studentService.deleteStudent(student.id);
      setNotice('Đã xóa sinh viên ' + student.mssv + ' và dữ liệu đăng ký.');
      setRevision(n => n + 1);
    } catch (err) { setError(errorText(err)); }
  }

  const action = selected ? 'Thêm sinh viên' : 'Thêm lớp';
  return (
    <div className="space-y-5">
      {classId > 0 && <button className="flex items-center gap-2 text-blue-700 text-sm" onClick={() => openClass()}>
        <ArrowLeft size={16}/> Danh sách lớp
      </button>}
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-2xl font-bold">{selected ? selected.class_name : 'Quản lý lớp và sinh viên'}</h2>
          <p className="text-sm mt-1 text-slate-500">{selected
            ? [selected.class_code, selected.academic_year, students.length + ' sinh viên'].join(' · ')
            : 'Chọn một lớp để xem danh sách sinh viên và tình trạng đăng ký khuôn mặt.'}</p>
        </div>
        {admin && !loading && <button className="btn primary ml-auto" disabled={saving} onClick={() => { setError(''); setEditing({}); }}>
          <Plus size={17}/>{action}
        </button>}
      </div>
      <input type="search" className="control max-w-lg" value={search} onChange={e => setSearch(e.target.value)}
        placeholder={selected ? 'Tìm theo MSSV, họ tên hoặc UID thẻ' : 'Tìm theo mã lớp hoặc tên lớp'}/>
      {!editing && error && <p className="error">{error}</p>}
      {notice && !error && <p role="status" className="text-sm bg-emerald-50 text-emerald-800 p-3 rounded-xl">{notice}</p>}
      {loading ? <p>Đang tải…</p> : !selected ? (
        <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {classes.filter(c => matches(c.class_code + ' ' + c.class_name)).map(c => (
            <button key={c.id} onClick={() => openClass(c.id)}
              className="panel text-left p-5 hover:border-blue-400 cursor-pointer flex flex-col gap-3">
              <span className="flex items-center justify-between w-full text-blue-700 font-bold text-sm">
                {c.class_code}<ArrowRight size={17}/>
              </span>
              <span className="font-semibold flex-1">{c.class_name}</span>
              <span className="flex items-center gap-2 text-sm text-slate-500">
                <Users size={16}/>{c.student_count} sinh viên · {c.academic_year}
              </span>
            </button>
          ))}
          {!classes.some(c => matches(c.class_code + ' ' + c.class_name)) && <p>Không tìm thấy lớp.</p>}
        </div>
      ) : (
        <div className="panel overflow-x-auto">
          <table className="data-table">
            <thead><tr><th>MSSV</th><th>Họ và tên</th><th>UID thẻ</th><th>Khuôn mặt</th><th>Thao tác</th></tr></thead>
            <tbody>{filtered.map(s => (
              <tr key={s.id}>
                <td className="font-mono">{s.mssv}</td>
                <td><Link className="font-semibold hover:text-blue-700" to={'/students/' + s.id}>{s.full_name}</Link>
                  <p className="text-xs text-slate-500 mt-1">{s.email}</p></td>
                <td>
                  {s.card_uid ? <span className="font-mono text-emerald-700">{s.card_uid}</span> :
                    admin ? <button className="btn text-blue-700 whitespace-nowrap" disabled={saving}
                      onClick={() => issue(s)}><CreditCard size={16}/>Cấp thẻ</button> : 'Chưa cấp'}
                </td>
                <td className={s.has_face_registered ? 'text-emerald-700' : 'text-amber-700'}>
                  {s.has_face_registered ? 'Đã đăng ký' : 'Chưa đăng ký'}
                </td>
                <td><div className="flex items-center flex-wrap gap-3 text-blue-700 whitespace-nowrap">
                  <Link to={'/students/' + s.id} className="flex items-center gap-1">
                    <Eye size={16}/>Chi tiết
                  </Link>
                  {admin && <>
                    {!s.has_face_registered && <button className="flex items-center gap-1" disabled={saving}
                      onClick={() => { setNotice(''); setUploading(s); }}><Camera size={16}/>Thêm khuôn mặt</button>}
                    <button title="Sửa sinh viên" disabled={saving} onClick={() => { setEditing(s); setError(''); }}><Pencil size={16}/></button>
                    <button title="Xóa sinh viên" disabled={saving} className="text-rose-600" onClick={() => remove(s)}><Trash2 size={16}/></button>
                  </>}
                </div></td>
              </tr>
            ))}</tbody>
          </table>
          {!filtered.length && <p className="text-center py-10 text-slate-500">Không có sinh viên phù hợp.</p>}
        </div>
      )}
      {issuing && <CardIssueDialog student={issuing.student} initialJob={issuing.job} onSuccess={cardIssued}
        onClose={() => { setIssuing(null); setRevision(n => n + 1); }}/>}
      {uploading && <FaceUploadDialog student={uploading} onClose={() => setUploading(null)} onSuccess={() => {
        setNotice('Đã đăng ký khuôn mặt cho ' + uploading.full_name + '.');
        setUploading(null);
        setRevision(n => n + 1);
      }}/>}
      {editing && <ManagementDialog title={editing.id ? 'Sửa sinh viên' : action} onClose={close}>
        <form className="grid gap-4" onSubmit={save}>
          {selected ? <>
            <p className="text-sm text-blue-700">{selected.class_code} · {selected.class_name}</p>
            <label className="field">MSSV<input required className="control" name="mssv" defaultValue={editing.mssv}
              pattern="[A-Za-z0-9_\-]{4,20}" title="4–20 chữ cái, chữ số, gạch ngang hoặc gạch dưới"/></label>
            <label className="field">Họ và tên<input required maxLength={100} className="control" name="full_name" defaultValue={editing.full_name}/></label>
            <label className="field">Email<input required type="email" maxLength={100} className="control" name="email" defaultValue={editing.email}/></label>
            {editing.card_uid ? <label className="field">UID thẻ (để trống để gỡ liên kết)
              <input name="card_uid" className="control" defaultValue={editing.card_uid}/></label> :
              <p className="text-xs text-slate-500">Sau khi lưu, chọn Cấp thẻ tại cột UID thẻ để ghi MSSV bằng RC522. Thẻ hỗ trợ tối đa 16 ký tự.</p>}
          </> : <>
            <label className="field">Mã lớp<input name="class_code" className="control" required maxLength={30}/></label>
            <label className="field">Tên lớp<input name="class_name" className="control" required maxLength={100}/></label>
            <label className="field">Niên khóa<input name="academic_year" className="control" required maxLength={20} placeholder="2026–2030"/></label>
          </>}
          {error && <p className="error">{error}</p>}
          <button disabled={saving} className="btn primary">{saving ? 'Đang lưu…' : 'Lưu thông tin'}</button>
        </form>
      </ManagementDialog>}
    </div>
  );
}
