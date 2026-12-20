import React, { useState, useEffect } from 'react';
import { 
  Users, 
  BookOpen, 
  CalendarCheck, 
  Clock, 
  Activity, 
  CheckCircle2, 
  XCircle, 
  RefreshCw 
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { sessionService } from '../services/sessionService';
import { reportService } from '../services/reportService';
import { authService } from '../services/authService';
import CameraTestPanel from '../components/CameraTestPanel';

export default function DashboardPage() {
  const [classes, setClasses] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchSummary = async () => {
    try {
      const [res, groups] = await Promise.all([reportService.getSummary(), sessionService.getClasses()]);
      setClasses(groups.data);
      setSummary(res.data);
    } catch (err) {
      console.error('Lỗi tải dữ liệu dashboard:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  if (loading && !summary) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-500 gap-2">
        <RefreshCw className="w-5 h-5 animate-spin" />
        <span>Đang nạp dữ liệu thống kê từ cơ sở dữ liệu...</span>
      </div>
    );
  }

  const statCards = [
    {
      label: 'Tổng số sinh viên',
      value: summary?.total_students || 0,
      icon: Users,
      color: 'blue',
      desc: 'Đã đăng ký trong hệ thống'
    },
    {
      label: 'Tổng số lớp',
      value: `${summary?.total_classes || 0} Lớp`,
      icon: BookOpen,
      color: 'indigo',
      desc: 'Quản lý đào tạo'
    },
    {
      label: 'Lượt điểm danh hôm nay',
      value: summary?.total_attendances_today || 0,
      icon: CalendarCheck,
      color: 'emerald',
      desc: `Tỷ lệ tham gia: ${summary?.attendance_rate || 0}%`
    },
    {
      label: 'Thời gian AI trung bình',
      value: `${summary?.average_processing_time_ms || 0} ms`,
      icon: Clock,
      color: 'amber',
      desc: 'Mô hình YuNet + SFace'
    }
  ];

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Bảng Điều Khiển Tổng Quan (Dashboard)</h2>
          <p className="text-sm text-slate-500 mt-1">
            Số liệu thống kê thời gian thực từ cơ sở dữ liệu và nhật ký xác minh AI.
          </p>
        </div>
        <button
          onClick={() => { setLoading(true); fetchSummary(); }}
          className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 font-medium text-xs flex items-center gap-1.5 shadow-sm transition-all"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Làm mới
        </button>
      </div>

      {/* 4 Thẻ chỉ số (Stat Cards) */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        {statCards.map((card, idx) => {
          const Icon = card.icon;
          return (
            <div key={idx} className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-sm flex items-start justify-between">
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">{card.label}</p>
                <h3 className="text-2xl font-extrabold text-slate-900 mt-2">{card.value}</h3>
                <p className="text-[11px] text-slate-400 mt-1">{card.desc}</p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-center text-blue-600 shrink-0">
                <Icon className="w-6 h-6" />
              </div>
            </div>
          );
        })}
      </div>

      {authService.getCurrentUser()?.role === 'admin' && <CameraTestPanel/>}

      <section>
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-bold">Lớp và sinh viên</h3>
          <Link className="text-sm text-blue-700 font-semibold" to="/students">Xem tất cả lớp</Link>
        </div>
        <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {classes.slice(0, 6).map(c => (
            <Link key={c.id} to={'/students?class=' + c.id} className="panel p-4 hover:border-blue-400">
              <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
                <strong className="text-blue-700">{c.class_code}</strong>{c.student_count} sinh viên
              </div>
              <div className="text-sm font-semibold mt-2">{c.class_name}</div>
            </Link>
          ))}
        </div>
      </section>

      {/* Bảng nhật ký xác minh AI gần nhất */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="w-5 h-5 text-blue-600" />
            <h3 className="font-bold text-slate-800 text-sm">Nhật Ký Xác Minh AI & Điểm Danh Gần Đây</h3>
          </div>
          <span className="text-xs text-slate-400">10 lượt xử lý mới nhất</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 font-semibold uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3 px-4">Thời gian</th>
                <th className="py-3 px-4">MSSV</th>
                <th className="py-3 px-4">Họ và Tên</th>
                <th className="py-3 px-4">Kết quả</th>
                <th className="py-3 px-4">Độ tương đồng</th>
                <th className="py-3 px-4">Độ trễ (ms)</th>
                <th className="py-3 px-4">Chi tiết / Lý do</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {summary?.recent_verifications?.length > 0 ? (
                summary.recent_verifications.map((log) => {
                  const isMatch = log.result_code === 'MATCH';
                  return (
                    <tr key={log.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-3 px-4 text-slate-500 font-mono">{log.created_at}</td>
                      <td className="py-3 px-4 font-mono font-bold text-slate-800">{log.mssv}</td>
                      <td className="py-3 px-4 font-medium">{log.student_name}</td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[10px] ${
                          isMatch ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
                        }`}>
                          {isMatch ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                          {log.result_code}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-mono font-semibold text-blue-600">
                        {log.verification_score !== null ? log.verification_score.toFixed(4) : '-'}
                      </td>
                      <td className="py-3 px-4 font-mono">{log.processing_time_ms} ms</td>
                      <td className="py-3 px-4 text-slate-500 max-w-xs truncate">
                        {log.failure_reason || 'Xác minh thành công'}
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan="7" className="text-center py-8 text-slate-400">
                    Chưa có nhật ký xác minh nào được ghi nhận.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
