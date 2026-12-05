import React, { useState, useEffect } from 'react';
import { BookOpen, Plus, School, Layers, RefreshCw } from 'lucide-react';
import { sessionService } from '../services/sessionService';

export default function ClassesPage() {
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);

  // Form tạo lớp
  const [classCode, setClassCode] = useState('');
  const [className, setClassName] = useState('');
  const [academicYear, setAcademicYear] = useState('2022-2026');

  // Form tạo môn học
  const [subjectCode, setSubjectCode] = useState('');
  const [subjectName, setSubjectName] = useState('');
  const [subjectDesc, setSubjectDesc] = useState('');

  const fetchData = async () => {
    try {
      setLoading(true);
      const [resC, resS] = await Promise.all([
        sessionService.getClasses(),
        sessionService.getSubjects()
      ]);
      setClasses(resC.data);
      setSubjects(resS.data);
    } catch (err) {
      console.error('Lỗi nạp dữ liệu:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Quản Lý Lớp Sinh Hoạt & Môn Học</h2>
        <p className="text-sm text-slate-500 mt-1">
          Danh mục đơn vị đào tạo, học phần và số lượng sinh viên liên kết.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Bảng Danh sách Lớp */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <School className="w-5 h-5 text-blue-600" />
              <h3 className="font-bold text-slate-800 text-sm">Danh Sách Lớp Học ({classes.length})</h3>
            </div>
            <button onClick={fetchData} className="text-slate-400 hover:text-slate-600">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            {classes.map((c) => (
              <div key={c.id} className="py-3 flex items-center justify-between">
                <div>
                  <div className="font-bold text-slate-800 font-mono">{c.class_code}</div>
                  <div className="text-slate-500 mt-0.5">{c.class_name}</div>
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
        </div>

        {/* Bảng Danh sách Môn Học */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-indigo-600" />
              <h3 className="font-bold text-slate-800 text-sm">Danh Mục Học Phần ({subjects.length})</h3>
            </div>
            <button onClick={fetchData} className="text-slate-400 hover:text-slate-600">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            {subjects.map((sub) => (
              <div key={sub.id} className="py-3">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-800 font-mono text-xs">{sub.subject_code}</span>
                  <span className="text-[10px] bg-slate-100 px-2 py-0.5 rounded text-slate-500 font-semibold">
                    Học phần bắt buộc
                  </span>
                </div>
                <div className="font-semibold text-slate-700 mt-1">{sub.subject_name}</div>
                {sub.description && (
                  <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">{sub.description}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
