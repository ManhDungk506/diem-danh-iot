import React from 'react';
import { Camera, CameraOff, AlertCircle, Sparkles } from 'lucide-react';

export default function CameraPreview({
  videoRef,
  isActive,
  error,
  mode = 'attendance', // 'attendance' | 'face_reg' | 'qr'
  onToggleCamera,
  guideText = 'Đưa mã QR hoặc nhìn thẳng vào webcam',
  countdown = null // Số giây đếm ngược: 3, 2, 1 hoặc null
}) {
  return (
    <div className="relative bg-slate-900 rounded-2xl overflow-hidden aspect-4/3 flex items-center justify-center border border-slate-700 shadow-inner group">
      {/* Video Element */}
      <video
        ref={videoRef}
        autoPlay
        playsInline
        muted
        className={`w-full h-full object-cover ${isActive ? 'block' : 'hidden'}`}
      />

      {/* Hiển thị khi camera chưa bật hoặc lỗi */}
      {!isActive && (
        <div className="flex flex-col items-center justify-center p-6 text-center text-slate-400">
          {error ? (
            <>
              <AlertCircle className="w-12 h-12 text-rose-500 mb-3" />
              <p className="text-sm text-rose-400 max-w-xs">{error}</p>
            </>
          ) : (
            <>
              <CameraOff className="w-12 h-12 text-slate-600 mb-3" />
              <p className="text-sm font-medium text-slate-300">Webcam hiện đang tắt</p>
              <p className="text-xs text-slate-500 mt-1">Bấm nút bên dưới để cấp quyền và mở camera</p>
            </>
          )}

          <button
            onClick={onToggleCamera}
            className="mt-4 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center gap-2 shadow-lg shadow-blue-600/30 transition-all"
          >
            <Camera className="w-4 h-4" /> Bật Camera Laptop
          </button>
        </div>
      )}

      {/* Khung hướng dẫn quét (Overlay Guide) khi camera đang chạy */}
      {isActive && (
        <>
          {/* Khung định vị khuôn mặt / QR */}
          <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
            {mode === 'qr' ? (
              <div className="w-64 h-64 border-2 border-dashed border-emerald-400 rounded-2xl relative shadow-lg">
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 bg-emerald-500 text-slate-950 font-bold text-[10px] px-2.5 py-0.5 rounded-full uppercase tracking-wider">
                  Vùng quét mã QR
                </div>
              </div>
            ) : (
              <div className="w-56 h-72 border-2 border-dashed border-blue-400 rounded-full relative shadow-lg">
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 bg-blue-500 text-white font-bold text-[10px] px-2.5 py-0.5 rounded-full uppercase tracking-wider">
                  Vị trí khuôn mặt
                </div>
              </div>
            )}
          </div>

          {/* VÙNG ĐẾM NGƯỢC CHUẨN BỊ CHỤP (COUNTDOWN OVERLAY) */}
          {countdown !== null && countdown > 0 && (
            <div className="absolute inset-0 bg-slate-950/60 backdrop-blur-[2px] flex flex-col items-center justify-center z-10 animate-fade-in pointer-events-none">
              <div className="w-24 h-24 rounded-full bg-blue-600/90 text-white flex items-center justify-center font-extrabold text-5xl shadow-2xl shadow-blue-500/50 border-4 border-white/80 animate-bounce">
                {countdown}
              </div>
              <p className="text-white font-bold text-sm mt-4 text-center px-4 drop-shadow-md">
                HÃY HẠ THẺ XUỐNG & NHÌN THẲNG VÀO CAMERA
              </p>
              <p className="text-blue-300 text-xs mt-1 drop-shadow">
                Tự động chụp sau {countdown} giây...
              </p>
            </div>
          )}

          {/* Dải thông báo phía dưới camera */}
          <div className="absolute bottom-3 inset-x-3 bg-slate-950/80 backdrop-blur-md rounded-xl p-2.5 flex items-center justify-between text-xs text-slate-200 border border-slate-800 z-10">
            <div className="flex items-center gap-2 truncate">
              <span className={`w-2 h-2 rounded-full shrink-0 ${countdown ? 'bg-amber-400 animate-ping' : 'bg-emerald-400 animate-pulse'}`}></span>
              <span className="truncate font-medium">{guideText}</span>
            </div>
            <button
              onClick={onToggleCamera}
              className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] shrink-0 font-medium border border-slate-700"
            >
              Tắt Camera
            </button>
          </div>
        </>
      )}
    </div>
  );
}
