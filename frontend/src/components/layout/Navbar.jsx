import React from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut, User as UserIcon, Shield, Cpu } from 'lucide-react';
import { authService } from '../../services/authService';

export default function Navbar() {
  const navigate = useNavigate();
  const user = authService.getCurrentUser() || { full_name: 'Quản trị viên', role: 'admin' };

  const handleLogout = () => {
    authService.logout();
    navigate('/login');
  };

  return (
    <header className="h-16 bg-white border-b border-slate-200 px-3 sm:px-6 flex items-center justify-between sticky top-0 z-20">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
          <Cpu className="w-6 h-6" />
        </div>
        <div>
          <h1 className="font-bold text-slate-800 text-sm sm:text-lg leading-tight">Hệ Thống Điểm Danh Sinh Viên IoT & AI</h1>
          <p className="hidden sm:block text-xs text-slate-500">QR Code • Xác minh Khuôn mặt AI • Thiết bị IoT</p>
        </div>
      </div>

      <div className="flex items-center gap-4">
        <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-200 text-sm">
          <div className="w-7 h-7 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-xs">
            {user.role === 'admin' ? <Shield className="w-4 h-4" /> : <UserIcon className="w-4 h-4" />}
          </div>
          <div>
            <div className="font-semibold text-slate-800 text-xs">{user.full_name}</div>
            <div className="text-[10px] text-slate-500 uppercase font-medium">{user.role}</div>
          </div>
        </div>

        <button
          onClick={handleLogout}
          title="Đăng xuất"
          className="p-2 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50 transition-colors"
        >
          <LogOut className="w-5 h-5" />
        </button>
      </div>
    </header>
  );
}
