import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Users,
  BookOpen,
  CalendarDays,
  Cpu,
  FileText,
  Settings,
  CreditCard,
  UserCheck,
} from 'lucide-react';
import { authService } from '../../services/authService';

const groups = [
  ['Tổng quan', [['/dashboard', 'Dashboard', LayoutDashboard]]],
  ['Quản lý đào tạo', [
    ['/students', 'Sinh viên', Users],
    ['/lecturers', 'Giảng viên', UserCheck, true],
    ['/training/classes', 'Lớp sinh hoạt', BookOpen, true],
    ['/training/subjects', 'Môn học', BookOpen, true],
    ['/training/courses', 'Lớp học phần', BookOpen],
  ]],
  ['Điểm danh', [
    ['/sessions', 'Quản lý buổi học', CalendarDays],
    ['/session-attendance', 'Điểm danh theo buổi', UserCheck],
    ['/rfid-cards', 'Cấp và quản lý RFID', CreditCard, true],
    ['/attendance-history', 'Lịch sử', FileText],
    ['/reports', 'Báo cáo', FileText],
  ]],
  ['Thiết bị và AI', [
    ['/devices', 'Thiết bị ESP32-S3', Cpu],
    ['/ai-analysis', 'Phân tích AI', Cpu],
  ]],
  ['Quản trị', [
    ['/accounts', 'Tài khoản và phân quyền', Settings, true],
    ['/system-logs', 'Nhật ký hệ thống', FileText, true],
  ]],
];

export default function Sidebar() {
  const isAdmin = authService.getCurrentUser()?.role === 'admin';

  return (
    <aside className="w-64 bg-slate-900 text-slate-300 shrink-0 max-lg:w-48 max-sm:w-full">
      <nav aria-label="Điều hướng chính" className="px-3 py-4 space-y-4">
        {groups.map(([title, items]) => {
          const visible = items.filter(([, , , adminOnly]) => !adminOnly || isAdmin);
          if (!visible.length) return null;
          return (
            <section key={title}>
              <h2 className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-400">{title}</h2>
              <ul>
                {visible.map(([to, label, Icon]) => (
                  <li key={to}>
                    <NavLink to={to} className={({ isActive }) =>
                      'flex items-center gap-2 rounded-lg px-3 py-2 text-sm ' +
                      (isActive ? 'bg-blue-600 text-white' : 'hover:bg-slate-800')
                    }>
                      <Icon className="w-4 h-4 shrink-0" />
                      <span>{label}</span>
                    </NavLink>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </nav>
    </aside>
  );
}
