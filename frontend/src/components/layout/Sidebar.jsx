import React from 'react';
import { NavLink } from 'react-router-dom';
import { authService } from '../../services/authService';
import { 
  LayoutDashboard, 
  QrCode, 
  Users, 
  BookOpen, 
  CalendarDays, 
  Cpu, 
  FileText, 
  Settings 
} from 'lucide-react';

const navItems = [
  { to: '/dashboard', label: 'Tổng quan (Dashboard)', icon: LayoutDashboard },
  { to: '/attendance', label: 'Điểm danh QR & AI', icon: QrCode, badge: 'Chính' },
  { to: '/students', label: 'Quản lý lớp và sinh viên', icon: Users },
  { to: '/sessions', label: 'Quản lý buổi học', icon: CalendarDays },
  { to: '/classes', label: 'Quản lý môn học', lecturerLabel: 'Môn học của tôi', icon: BookOpen },
  { to: '/device-simulator', label: 'Mô phỏng IoT (LCD)', icon: Cpu },
  { to: '/reports', label: 'Lịch sử & Báo cáo', icon: FileText },
  { to: '/settings', label: 'Cài đặt Ngưỡng AI', icon: Settings },
];

export default function Sidebar() {
  const admin = authService.getCurrentUser()?.role === 'admin';
  return (
    <aside className="w-16 lg:w-68 bg-slate-900 text-slate-300 flex flex-col shrink-0 min-h-[calc(100vh-4rem)]">
      <nav className="p-1 lg:p-4 space-y-1.5 flex-1">
        <div className="hidden lg:block text-[11px] font-bold text-slate-500 uppercase tracking-wider px-3 mb-2">
          Điều hướng nghiệp vụ
        </div>
        {navItems.map((item) => {
          const Icon = item.icon;
          const label = admin ? item.label : item.lecturerLabel || item.label;
          return (
            <NavLink
              key={item.to} title={label} aria-label={label}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-md shadow-blue-600/30 font-semibold'
                    : 'hover:bg-slate-800 text-slate-400 hover:text-slate-200'
                }`
              }
            >
              <div className="flex items-center gap-3">
                <Icon className="w-5 h-5 shrink-0" />
                <span className="hidden lg:inline">{label}</span>
              </div>
              {item.badge && (
                <span className="hidden lg:inline text-[10px] font-bold uppercase tracking-wider bg-emerald-500/20 text-emerald-400 px-2 py-0.5 rounded-full border border-emerald-500/30">
                  {item.badge}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="hidden lg:block p-4 border-t border-slate-800">
        <div className="bg-slate-800/60 rounded-xl p-3 border border-slate-700/50">
          <div className="flex items-center gap-2 mb-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
            <span className="text-xs font-semibold text-slate-200">Trạng thái Hệ thống</span>
          </div>
          <p className="text-[11px] text-slate-400">AI YuNet + SFace: Đã sẵn sàng</p>
          <p className="text-[11px] text-slate-400">Webcam: Kết nối chuẩn</p>
        </div>
      </div>
    </aside>
  );
}
