import React from 'react';
import { CheckCircle2, XCircle, AlertCircle, Clock, Camera, RefreshCw, ArrowRight } from 'lucide-react';

export default function AttendanceResult({ result, onReset, onRetryFace }) {
  if (!result) return null;

  const isSuccess = result.success;
  const isAlreadyAttended = result.result_code === 'ALREADY_ATTENDED';
  const canRetryFace = !isSuccess && !isAlreadyAttended && (result.remaining_attempts > 0) && onRetryFace;

  return (
    <div className={`rounded-2xl border p-5 shadow-sm transition-all duration-300 ${
      isSuccess 
        ? 'bg-emerald-50 border-emerald-200' 
        : isAlreadyAttended
        ? 'bg-amber-50 border-amber-200'
        : 'bg-rose-50 border-rose-200'
    }`}>
      {/* Header trạng thái */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className={`w-12 h-12 rounded-2xl flex items-center justify-center shrink-0 shadow-md ${
            isSuccess 
              ? 'bg-emerald-500 text-white shadow-emerald-500/30' 
              : isAlreadyAttended
              ? 'bg-amber-500 text-white shadow-amber-500/30'
              : 'bg-rose-500 text-white shadow-rose-500/30'
          }`}>
            {isSuccess ? (
              <CheckCircle2 className="w-7 h-7" />
            ) : isAlreadyAttended ? (
              <AlertCircle className="w-7 h-7" />
            ) : (
              <XCircle className="w-7 h-7" />
            )}
          </div>
          <div>
            <h3 className={`font-bold text-base ${
              isSuccess ? 'text-emerald-900' : isAlreadyAttended ? 'text-amber-900' : 'text-rose-900'
            }`}>
              {isSuccess ? 'ĐIỂM DANH THÀNH CÔNG' : isAlreadyAttended ? 'ĐÃ ĐIỂM DANH TRƯỚC ĐÓ' : 'XÁC MINH THẤT BẠI'}
            </h3>
            <p className="text-xs text-slate-600 mt-0.5">
              Mã kết quả: <span className="font-mono font-bold">{result.result_code}</span>
            </p>
          </div>
        </div>

        {onReset && (
          <button
            onClick={onReset}
            className="px-3 py-1.5 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-700 flex items-center gap-1.5 shadow-sm transition-all shrink-0"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Quét thẻ khác
          </button>
        )}
      </div>

      {/* Thông tin chi tiết */}
      <div className="bg-white/80 rounded-xl p-4 border border-slate-200/60 space-y-2 text-xs">
        <div className="flex justify-between items-center py-1 border-b border-slate-100">
          <span className="text-slate-500">Mã số sinh viên (MSSV):</span>
          <span className="font-mono font-bold text-slate-800 text-sm">{result.mssv}</span>
        </div>
        
        {result.student_name && (
          <div className="flex justify-between items-center py-1 border-b border-slate-100">
            <span className="text-slate-500">Họ và tên:</span>
            <span className="font-bold text-slate-800">{result.student_name}</span>
          </div>
        )}

        {result.verification_score !== undefined && result.verification_score !== null && (
          <div className="flex justify-between items-center py-1 border-b border-slate-100">
            <span className="text-slate-500">Độ tương đồng AI (Cosine Score):</span>
            <span className={`font-mono font-bold ${isSuccess ? 'text-emerald-600' : 'text-rose-600'}`}>
              {result.verification_score.toFixed(4)} (Ngưỡng đạt: 0.4800)
            </span>
          </div>
        )}

        <div className="flex justify-between items-center py-1 border-b border-slate-100">
          <span className="text-slate-500 flex items-center gap-1">
            <Clock className="w-3 h-3 text-slate-400" /> Tổng thời gian xử lý:
          </span>
          <span className="font-mono font-semibold text-slate-700">{result.processing_time_ms} ms</span>
        </div>

        {!isSuccess && !isAlreadyAttended && (
          <div className="flex justify-between items-center py-1 border-b border-slate-100">
            <span className="text-slate-500">Số lần thử còn lại:</span>
            <span className={`font-bold font-mono ${result.remaining_attempts <= 1 ? 'text-rose-600 font-extrabold' : 'text-slate-700'}`}>
              {result.remaining_attempts} / 3
            </span>
          </div>
        )}

        {result.failure_reason && (
          <div className="pt-2 text-rose-700 bg-rose-50/70 p-2.5 rounded-lg border border-rose-200 text-xs">
            <span className="font-bold">Nguyên nhân:</span> {result.failure_reason}
          </div>
        )}
      </div>

      {/* Cụm nút hành động khi thất bại: Thử lại khuôn mặt ngay không cần quét lại QR */}
      {canRetryFace && (
        <div className="mt-4 pt-3 border-t border-rose-200/60 flex flex-col sm:flex-row gap-2">
          <button
            onClick={onRetryFace}
            className="flex-1 py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md shadow-blue-600/30 transition-all"
          >
            <Camera className="w-4 h-4" /> Thử Lại Chụp Khuôn Mặt (Không Cần Quét Lại QR)
          </button>
          <button
            onClick={onReset}
            className="py-2.5 px-3 rounded-xl bg-white hover:bg-slate-100 text-slate-700 font-semibold text-xs border border-slate-200 flex items-center justify-center gap-1.5 transition-all"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Quét Mã Khác
          </button>
        </div>
      )}

      {isSuccess && onReset && (
        <div className="mt-4 pt-3 border-t border-emerald-200/60">
          <button
            onClick={onReset}
            className="w-full py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md shadow-emerald-600/30 transition-all"
          >
            Lượt Điểm Danh Tiếp Theo <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}
