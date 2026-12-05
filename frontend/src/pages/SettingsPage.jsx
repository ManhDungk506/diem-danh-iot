import React from 'react';
import { Settings, Sliders, Shield, Database, Cpu, CheckCircle2 } from 'lucide-react';

export default function SettingsPage() {
  return (
    <div className="space-y-8 max-w-4xl">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Cấu Hình Ngưỡng AI & Tham Số Hệ Thống</h2>
        <p className="text-sm text-slate-500 mt-1">
          Các thông số nhận diện sinh trắc học và chính sách chống gian lận được áp dụng cho toàn bộ trạm điểm danh.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Khối cấu hình AI */}
        <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <Sliders className="w-5 h-5 text-blue-600" />
            <h3 className="font-bold text-slate-800 text-sm">Tham Số Mô Hình SFace</h3>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <div className="flex justify-between items-center mb-1">
                <span className="font-semibold text-slate-700">Ngưỡng Khớp Khuôn Mặt (MATCH Threshold):</span>
                <span className="font-mono font-bold text-blue-600">0.4800</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Cosine Similarity tối thiểu giữa vector webcam và vector tham chiếu để được ghi nhận điểm danh (Chuẩn OpenCV Zoo: 0.363).
              </p>
            </div>

            <div className="pt-2">
              <div className="flex justify-between items-center mb-1">
                <span className="font-semibold text-slate-700">Vùng Nghi Vấn (UNCERTAIN Lower Bound):</span>
                <span className="font-mono font-bold text-amber-600">0.3800</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Nếu điểm tương đồng nằm trong [0.38 - 0.48], hệ thống yêu cầu sinh viên đứng thẳng và thử lại.
              </p>
            </div>

            <div className="pt-2">
              <div className="flex justify-between items-center mb-1">
                <span className="font-semibold text-slate-700">Độ Tin Cậy Phát Hiện (YuNet Confidence):</span>
                <span className="font-mono font-bold text-emerald-600">0.7500</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Ngưỡng lọc bounding box phát hiện khuôn mặt để loại trừ bóng hoặc vật thể nhầm lẫn.
              </p>
            </div>
          </div>
        </div>

        {/* Khối chính sách khóa & Toàn vẹn */}
        <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <Shield className="w-5 h-5 text-indigo-600" />
            <h3 className="font-bold text-slate-800 text-sm">Chính Sách Chống Gian Lận (Anti-Fraud)</h3>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <div className="flex justify-between items-center mb-1">
                <span className="font-semibold text-slate-700">Giới Hạn Thử Sai Liên Tiếp:</span>
                <span className="font-mono font-bold text-rose-600">3 Lần</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Sau 3 lần liên tiếp sai khuôn mặt trong cùng 1 buổi học, sinh viên sẽ bị tạm khóa.
              </p>
            </div>

            <div className="pt-2">
              <div className="flex justify-between items-center mb-1">
                <span className="font-semibold text-slate-700">Thời Gian Tạm Khóa (Lockout Duration):</span>
                <span className="font-mono font-bold text-slate-800">30 Giây</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Ngăn chặn hành vi liên tục đổi góc mặt hoặc dùng thẻ của bạn bè để thử vận may.
              </p>
            </div>

            <div className="pt-2">
              <div className="flex justify-between items-center mb-1">
                <span className="font-semibold text-slate-700">Ràng Buộc Điểm Danh Trùng:</span>
                <span className="font-mono font-bold text-emerald-600">Bắt Buộc (DB Constraint)</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Khóa UNIQUE(session_id, student_id) tại database ngăn ghi nhận trùng ở cấp độ transaction.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
