import React, { useState, useEffect } from 'react';
import { BookOpen, Plus, School, Layers, RefreshCw, Users, Trash2 } from 'lucide-react';
import { sessionService } from '../services/sessionService';
import { useParams } from 'react-router-dom';
import { authService } from '../services/authService';
import { studentService } from '../services/studentService';
import { extractErrorMessage } from '../utils/errorMapper';

export default function ClassesPage() {
  const { section = 'courses' } = useParams();
  const admin = authService.getCurrentUser()?.role === 'admin';
  const [lecturers, setLecturers] = useState([]);
  const [lecturerId, setLecturerId] = useState('');
  const [credits, setCredits] = useState('');
  const [editing, setEditing] = useState(null);
  const [status, setStatus] = useState('active');

  function openEditor(kind, item = null) {
    setEditing(item);
    setStatus(item?.status || 'active');
    setErrorMsg(null);
    setActiveModal(kind);
    if (kind === 'class') {
      setClassCode(item?.class_code || '');
      setClassName(item?.class_name || '');
      setAcademicYear(item?.academic_year || '');
    } else if (kind === 'subject') {
      setSubjectCode(item?.subject_code || '');
      setSubjectName(item?.subject_name || '');
      setSubjectDesc(item?.description || '');
      setCredits(item?.credits ?? '');
    } else {
      setCourseCode(item?.course_code || '');
      setCourseName(item?.course_name || '');
      setCourseSubjectId(item?.subject_id || '');
      setCourseClassId(item?.class_id || '');
      setCourseSemester(item?.semester || '');
      setLecturerId(item?.lecturer_id || '');
    }
  }

  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [courses, setCourses] = useState([]);
  const [allStudents, setAllStudents] = useState([]);
  const [loading, setLoading] = useState(true);

  // Modal tạo lớp / môn / học phần / đăng ký sinh viên
  const [activeModal, setActiveModal] = useState(null); // 'class' | 'subject' | 'course' | 'enroll'
  const [errorMsg, setErrorMsg] = useState(null);

  // Form Class
  const [classCode, setClassCode] = useState('');
  const [className, setClassName] = useState('');
  const [academicYear, setAcademicYear] = useState('2022-2026');

  // Form Subject
  const [subjectCode, setSubjectCode] = useState('');
  const [subjectName, setSubjectName] = useState('');
  const [subjectDesc, setSubjectDesc] = useState('');

  // Form Course
  const [courseCode, setCourseCode] = useState('');
  const [courseName, setCourseName] = useState('');
  const [courseSubjectId, setCourseSubjectId] = useState('');
  const [courseClassId, setCourseClassId] = useState('');
  const [courseSemester, setCourseSemester] = useState('HK1 2026-2027');

  // Modal Enroll sinh viên vào Course
  const [selectedCourse, setSelectedCourse] = useState(null);
  const [classMembers, setClassMembers] = useState(null);
  const [courseStudents, setCourseStudents] = useState([]);
  const [selectedStudentIds, setSelectedStudentIds] = useState([]);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [resC, resS, resCourses, resStudents, resLecturers] = await Promise.all([
        sessionService.getClasses(),
        sessionService.getSubjects(),
        sessionService.getCourses(),
        admin ? studentService.getStudents({ limit: 200 }) : null,
        admin ? sessionService.getLecturers() : null,
      ]);
      setClasses(resC.data);
      setSubjects(resS.data);
      setCourses(resCourses.data);
      if (resStudents) setAllStudents(resStudents.data);
      if (resLecturers) setLecturers(resLecturers.data);
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi nạp dữ liệu lớp học và môn học.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreateClass = async (e) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const data = {
        class_code: classCode.trim(),
        class_name: className.trim(),
        academic_year: academicYear.trim(),
        status,
      };
      await (editing ? sessionService.updateClass(editing.id, data) : sessionService.createClass(data));
      setActiveModal(null);
      setClassCode('');
      setClassName('');
      fetchData();
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi tạo lớp học.'));
    }
  };

  const handleCreateSubject = async (e) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const data = {
        subject_code: subjectCode.trim(),
        subject_name: subjectName.trim(),
        description: subjectDesc.trim() || null,
        credits: credits === "" ? null : Number(credits),
        status,
      };
      await (editing ? sessionService.updateSubject(editing.id, data) : sessionService.createSubject(data));
      setActiveModal(null);
      setSubjectCode('');
      setSubjectName('');
      setSubjectDesc('');
      fetchData();
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi tạo môn học.'));
    }
  };

  const handleCreateCourse = async (e) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const data = {
        course_code: courseCode.trim(),
        course_name: courseName.trim(),
        subject_id: parseInt(courseSubjectId, 10),
        class_id: courseClassId ? parseInt(courseClassId, 10) : null,
        semester: courseSemester.trim(),
        lecturer_id: Number(lecturerId),
        status,
      };
      await (editing ? sessionService.updateCourse(editing.id, data) : sessionService.createCourse(data));
      setActiveModal(null);
      setCourseCode('');
      setCourseName('');
      fetchData();
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi tạo lớp học phần.'));
    }
  };

  const openEnrollModal = async (course) => {
    setSelectedCourse(course);
    setSelectedStudentIds([]);
    setErrorMsg(null);
    setActiveModal('enroll');
    try {
      const res = await sessionService.getCourseStudents(course.id);
      setCourseStudents(res.data);
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi tải danh sách sinh viên học phần.'));
    }
  };

  const handleEnrollSubmit = async () => {
    if (!admin || !selectedCourse || selectedStudentIds.length === 0) return;
    try {
      await sessionService.enrollStudents(selectedCourse.id, selectedStudentIds);
      const res = await sessionService.getCourseStudents(selectedCourse.id);
      setCourseStudents(res.data);
      setSelectedStudentIds([]);
      fetchData();
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi gán sinh viên.'));
    }
  };

  const handleUnenroll = async (studentId) => {
    if (!admin || !selectedCourse) return;
    try {
      await sessionService.unenrollStudent(selectedCourse.id, studentId);
      const res = await sessionService.getCourseStudents(selectedCourse.id);
      setCourseStudents(res.data);
      fetchData();
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Lỗi xóa sinh viên khỏi học phần.'));
    }
  };

  const enrolledIds = new Set(courseStudents.map((s) => s.id));
  const availableToEnroll = allStudents.filter((s) => !enrolledIds.has(s.id));

  return (
    <div className="space-y-8">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">{{ courses: 'Lớp học phần', classes: 'Lớp sinh hoạt', subjects: 'Môn học' }[section]}</h2>
          <p className="text-sm text-slate-500 mt-1">
            Tạo môn học, lớp học phần và gán danh sách sinh viên tham gia từng học phần.
          </p>
        </div>

        {admin && <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={() => openEditor('course')}
            className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" /> Tạo Lớp Học Phần
          </button>
          <button
            onClick={() => openEditor('subject')}
            className="px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" /> Thêm Môn Học
          </button>
          <button
            onClick={() => openEditor('class')}
            className="px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 font-semibold text-xs flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" /> Thêm Lớp Sinh Hoạt
          </button>
        </div>}
      </div>
      {errorMsg && !activeModal && <p role="alert" className="text-rose-700">{errorMsg}</p>}

      {/* Bảng Lớp Học Phần (Courses) */}
      {section === "courses" && <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <Layers className="w-5 h-5 text-blue-600" />
            <h3 className="font-bold text-slate-800 text-sm">Lớp Học Phần ({courses.length})</h3>
          </div>
          <button onClick={fetchData} className="text-slate-400 hover:text-slate-600">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 font-semibold uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3 px-4">Mã Học Phần</th>
                <th className="py-3 px-4">Tên Lớp Học Phần</th>
                <th className="py-3 px-4">Môn Học</th>
                <th className="py-3 px-4">Giảng Viên</th>
                <th className="py-3 px-4">Học Kỳ</th>
                <th className="py-3 px-4">Sĩ Số</th>
                <th className="py-3 px-4 text-right">Thao Tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {courses.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70">
                  <td className="py-3 px-4 font-mono font-bold text-blue-700">{c.course_code} {admin && <button className="ml-2 underline" onClick={() => openEditor("course", c)}>Sửa</button>}</td>
                  <td className="py-3 px-4 font-semibold text-slate-800">{c.course_name}</td>
                  <td className="py-3 px-4">{c.subject_name}</td>
                  <td className="py-3 px-4">{c.lecturer_name || '-'}</td>
                  <td className="py-3 px-4 font-mono text-[11px]">{c.semester}</td>
                  <td className="py-3 px-4">
                    <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-bold text-[11px] border border-emerald-200">
                      {c.enrolled_count} SV
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => openEnrollModal(c)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold text-xs border border-blue-200"
                    >
                      <Users className="w-3.5 h-3.5" /> Danh Sách SV
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>}

      {section !== "courses" && <div className="grid grid-cols-1 gap-8">
        {/* Bảng Danh sách Lớp */}
        {section === "classes" && <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <School className="w-5 h-5 text-blue-600" />
              <h3 className="font-bold text-slate-800 text-sm">Lớp Sinh Hoạt ({classes.length})</h3>
            </div>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            {classes.map((c) => (
              <div key={c.id} className="py-3 flex items-center justify-between">
                <div>
                  <div className="font-bold text-slate-800 font-mono">{c.class_code}</div>
                  <div className="text-slate-500 mt-0.5">{c.class_name}</div>
                  {admin && <button className="mr-3 text-blue-700" onClick={() => openEditor("class", c)}>Sửa</button>}
                  <button className="text-blue-700" onClick={async () => {
                    try {
                      const { data } = await studentService.getStudents({ class_id: c.id, limit: 500 });
                      setClassMembers({ name: c.class_name, students: data });
                    } catch (err) {
                      setErrorMsg(extractErrorMessage(err, 'Không tải được danh sách lớp.'));
                    }
                  }}>Danh sách sinh viên</button>
                </div>
                <div className="text-right">
                  <span className="px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 font-bold text-[10px] border border-blue-200">
                    {c.student_count || 0} Sinh viên
                  </span>
                  <div className="text-[10px] text-slate-400 mt-1 font-mono">{c.academic_year}</div>
                </div>
              </div>
            ))}
          </div>
        </div>}

        {/* Bảng Danh sách Môn Học */}
        {section === "subjects" && <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-indigo-600" />
              <h3 className="font-bold text-slate-800 text-sm">Danh Mục Môn Học ({subjects.length})</h3>
            </div>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            {subjects.map((sub) => (
              <div key={sub.id} className="py-3">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-800 font-mono text-xs">{sub.subject_code}</span>
                </div>
                <div className="font-semibold text-slate-700 mt-1">{sub.subject_name} · {sub.credits ?? "—"} tín chỉ · {sub.status === "active" ? "Hoạt động" : "Ngừng hoạt động"}</div>
                {admin && <button className="text-blue-700" onClick={() => openEditor("subject", sub)}>Sửa</button>}
                {sub.description && (
                  <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">{sub.description}</p>
                )}
              </div>
            ))}
          </div>
        </div>}
      </div>}

      {classMembers && <section className="rounded-xl border bg-white p-4">
        <header className="flex justify-between"><b>{classMembers.name}</b><button onClick={() => setClassMembers(null)}>Đóng</button></header>
        {classMembers.students.length ? <ul className="divide-y">
          {classMembers.students.map((student) => <li key={student.id} className="py-2">{student.mssv} · {student.full_name}</li>)}
        </ul> : <p>Lớp chưa có sinh viên.</p>}
      </section>}
      {/* MODAL TẠO MỚI LỚP / MÔN / HỌC PHẦN */}
      {(activeModal === 'class' || activeModal === 'subject' || activeModal === 'course') && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 shadow-2xl border border-slate-100 text-xs space-y-4">
            <h3 className="text-lg font-bold text-slate-800">
              {editing ? "Chỉnh sửa thông tin" : activeModal === 'class' ? 'Thêm Lớp Sinh Hoạt' : activeModal === 'subject' ? 'Thêm Môn Học Mới' : 'Tạo Lớp Học Phần'}
            </h3>

            {errorMsg && (
              <div className="p-3 rounded-xl bg-rose-50 text-rose-700 border border-rose-200">{errorMsg}</div>
            )}

            <label className="block">Trạng thái
            <select className="ml-2 rounded border p-2" value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="active">Đang hoạt động</option><option value="inactive">Ngừng hoạt động</option>
            </select>
          </label>
          {activeModal === 'class' && (
              <form onSubmit={handleCreateClass} className="space-y-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Mã lớp *</label>
                  <input required value={classCode} onChange={(e) => setClassCode(e.target.value)} placeholder="VD: D23_CNTT01" className="w-full px-3 py-2 rounded-xl border border-slate-300 font-mono" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Tên lớp *</label>
                  <input required value={className} onChange={(e) => setClassName(e.target.value)} placeholder="VD: Công nghệ thông tin 01 - K23" className="w-full px-3 py-2 rounded-xl border border-slate-300" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Niên khóa *</label>
                  <input required value={academicYear} onChange={(e) => setAcademicYear(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-300 font-mono" />
                </div>
                <div className="flex justify-end gap-2 pt-3">
                  <button type="button" onClick={() => setActiveModal(null)} className="px-4 py-2 rounded-xl border border-slate-200">Hủy</button>
                  <button type="submit" className="px-4 py-2 rounded-xl bg-blue-600 text-white font-semibold">Lưu Lớp</button>
                </div>
              </form>
            )}

            {activeModal === 'subject' && (
              <form onSubmit={handleCreateSubject} className="space-y-3">
                <label className="block">Số tín chỉ <input className="rounded border p-2" type="number" min="0" max="30" value={credits} onChange={(event) => setCredits(event.target.value)} /></label>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Mã môn học *</label>
                  <input required value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)} placeholder="VD: IOT202" className="w-full px-3 py-2 rounded-xl border border-slate-300 font-mono" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Tên môn học *</label>
                  <input required value={subjectName} onChange={(e) => setSubjectName(e.target.value)} placeholder="VD: Thiết kế hệ thống IoT" className="w-full px-3 py-2 rounded-xl border border-slate-300" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Mô tả</label>
                  <textarea value={subjectDesc} onChange={(e) => setSubjectDesc(e.target.value)} rows={2} className="w-full px-3 py-2 rounded-xl border border-slate-300" />
                </div>
                <div className="flex justify-end gap-2 pt-3">
                  <button type="button" onClick={() => setActiveModal(null)} className="px-4 py-2 rounded-xl border border-slate-200">Hủy</button>
                  <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 text-white font-semibold">Lưu Môn Học</button>
                </div>
              </form>
            )}

            {activeModal === 'course' && (
              <form onSubmit={handleCreateCourse} className="space-y-3">
                <label className="block">Giảng viên phụ trách
                  <select className="ml-2 rounded border p-2" required value={lecturerId} onChange={(event) => setLecturerId(event.target.value)}>
                    <option value="">Chọn giảng viên</option>
                    {lecturers.filter((lecturer) => lecturer.is_active).map((lecturer) => <option key={lecturer.id} value={lecturer.id}>{lecturer.full_name}</option>)}
                  </select>
                </label>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Mã lớp học phần *</label>
                  <input required value={courseCode} onChange={(e) => setCourseCode(e.target.value)} placeholder="VD: IOT101-N02" className="w-full px-3 py-2 rounded-xl border border-slate-300 font-mono" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Tên lớp học phần *</label>
                  <input required value={courseName} onChange={(e) => setCourseName(e.target.value)} placeholder="VD: Internet of Things - Nhóm 02" className="w-full px-3 py-2 rounded-xl border border-slate-300" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Môn học *</label>
                  <select required value={courseSubjectId} onChange={(e) => setCourseSubjectId(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-300 bg-white">
                    <option value="">-- Chọn môn học --</option>
                    {subjects.map((s) => <option key={s.id} value={s.id}>{s.subject_code} - {s.subject_name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Lớp sinh hoạt liên kết</label>
                  <select value={courseClassId} onChange={(e) => setCourseClassId(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-300 bg-white">
                    <option value="">-- Không giới hạn lớp --</option>
                    {classes.map((c) => <option key={c.id} value={c.id}>{c.class_code} - {c.class_name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Học kỳ</label>
                  <input required value={courseSemester} onChange={(e) => setCourseSemester(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-300" />
                </div>
                <div className="flex justify-end gap-2 pt-3">
                  <button type="button" onClick={() => setActiveModal(null)} className="px-4 py-2 rounded-xl border border-slate-200">Hủy</button>
                  <button type="submit" className="px-4 py-2 rounded-xl bg-blue-600 text-white font-semibold">Tạo Học Phần</button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* MODAL QUẢN LÝ SINH VIÊN TRONG HỌC PHẦN */}
      {activeModal === 'enroll' && selectedCourse && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-3xl max-w-2xl w-full p-6 shadow-2xl border border-slate-100 text-xs space-y-4 max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-800">
                  Sinh Viên Học Phần [{selectedCourse.course_code}]
                </h3>
                <p className="text-slate-500">{selectedCourse.course_name}</p>
              </div>
              <button onClick={() => setActiveModal(null)} className="text-slate-400 hover:text-slate-700 font-bold">Đóng</button>
            </div>

            {errorMsg && (
              <div className="p-2.5 rounded-xl bg-rose-50 text-rose-700 border border-rose-200">{errorMsg}</div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 overflow-y-auto flex-1">
              {/* Danh sách đã đăng ký */}
              <div className="border border-slate-200 rounded-2xl p-3 space-y-2">
                <h4 className="font-bold text-slate-700">Đã đăng ký ({courseStudents.length})</h4>
                <div className="divide-y divide-slate-100 max-h-64 overflow-y-auto">
                  {courseStudents.map((st) => (
                    <div key={st.id} className="py-2 flex items-center justify-between">
                      <div>
                        <div className="font-semibold text-slate-800">{st.full_name}</div>
                        <div className="font-mono text-[11px] text-slate-500">{st.mssv}</div>
                      </div>
                      <button disabled={!admin} onClick={() => handleUnenroll(st.id)} className="p-1.5 text-rose-500 hover:bg-rose-50 rounded-lg" title="Xóa khỏi học phần">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                  {courseStudents.length === 0 && <p className="text-slate-400 py-4 text-center">Chưa có sinh viên.</p>}
                </div>
              </div>

              {/* Thêm sinh viên vào học phần */}
              <div className="border border-slate-200 rounded-2xl p-3 space-y-2">
                <h4 className="font-bold text-slate-700">Thêm sinh viên vào học phần ({availableToEnroll.length})</h4>
                <div className="divide-y divide-slate-100 max-h-56 overflow-y-auto">
                  {availableToEnroll.map((st) => (
                    <label key={st.id} className="py-2 flex items-center gap-2.5 cursor-pointer hover:bg-slate-50 px-1 rounded">
                      <input
                        type="checkbox"
                        checked={selectedStudentIds.includes(st.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setSelectedStudentIds([...selectedStudentIds, st.id]);
                          } else {
                            setSelectedStudentIds(selectedStudentIds.filter((id) => id !== st.id));
                          }
                        }}
                      />
                      <div>
                        <div className="font-semibold text-slate-800">{st.full_name}</div>
                        <div className="font-mono text-[11px] text-slate-500">{st.mssv}</div>
                      </div>
                    </label>
                  ))}
                  {availableToEnroll.length === 0 && <p className="text-slate-400 py-4 text-center">Tất cả sinh viên đã có trong học phần.</p>}
                </div>
                <button
                  onClick={handleEnrollSubmit}
                  disabled={selectedStudentIds.length === 0}
                  className="w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold disabled:opacity-40"
                >
                  Thêm {selectedStudentIds.length > 0 ? `(${selectedStudentIds.length})` : ''} Sinh Viên
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
