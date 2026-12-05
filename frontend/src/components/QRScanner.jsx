import React, { useState, useEffect, useRef } from 'react';
import jsQR from 'jsqr';
import { QrCode, Search, RefreshCw, AlertTriangle, Keyboard } from 'lucide-react';

export default function QRScanner({
  videoRef,
  isActive,
  onScanSuccess,
  isScanning = true,
  onResetScan
}) {
  const [manualMSSV, setManualMSSV] = useState('');
  const [isManualMode, setIsManualMode] = useState(false);
  const scanIntervalRef = useRef(null);

  // Vòng lặp giải mã QR thời gian thực từ video frame sử dụng jsQR
  useEffect(() => {
    if (!isActive || !isScanning || isManualMode) {
      if (scanIntervalRef.current) {
        clearInterval(scanIntervalRef.current);
      }
      return;
    }

    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');

    scanIntervalRef.current = setInterval(() => {
      if (!videoRef.current || videoRef.current.readyState !== videoRef.current.HAVE_ENOUGH_DATA) {
        return;
      }

      const video = videoRef.current;
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

      const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
      const code = jsQR(imageData.data, imageData.width, imageData.height, {
        inversionAttempts: 'dontInvert',
      });

      if (code && code.data && code.data.trim()) {
        const decodedText = code.data.trim();
        // Phát hiện mã QR thành công
        onScanSuccess(decodedText, 'physical_qr');
      }
    }, 250); // Quét mỗi 250ms để tối ưu CPU

    return () => {
      if (scanIntervalRef.current) {
        clearInterval(scanIntervalRef.current);
      }
    };
  }, [isActive, isScanning, isManualMode, videoRef, onScanSuccess]);

  const handleManualSubmit = (e) => {
    e.preventDefault();
    if (!manualMSSV.trim()) return;
    onScanSuccess(manualMSSV.trim(), 'manual_test');
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <QrCode className="w-5 h-5 text-blue-600" />
          <h2 className="font-bold text-slate-800 text-sm">Bộ Đọc QR Thẻ Sinh Viên</h2>
        </div>
        <button
          onClick={() => setIsManualMode(!isManualMode)}
          className={`text-xs px-2.5 py-1 rounded-lg flex items-center gap-1 font-medium border transition-colors ${
            isManualMode 
              ? 'bg-amber-50 text-amber-700 border-amber-300' 
              : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
          }`}
        >
          <Keyboard className="w-3.5 h-3.5" />
          {isManualMode ? 'Trở lại Quét Webcam' : 'Nhập MSSV Thử Nghiệm'}
        </button>
      </div>

      {isManualMode ? (
        /* CHẾ ĐỘ THỬ NGHIỆM THỦ CÔNG */
        <div className="space-y-3">
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex items-start gap-2.5 text-xs text-amber-800">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-bold">CHẾ ĐỘ THỬ NGHIỆM (MANUAL TEST MODE):</span>
              <p className="mt-0.5 text-amber-700">
                Chế độ này phục vụ kiểm thử nghiệp vụ API khi không có thẻ QR vật lý.
                Hệ thống sẽ đánh dấu rõ đây là nhập liệu thủ công.
              </p>
            </div>
          </div>

          <form onSubmit={handleManualSubmit} className="flex gap-2">
            <div className="relative flex-1">
              <input
                type="text"
                placeholder="Nhập MSSV (ví dụ: 22123456)..."
                value={manualMSSV}
                onChange={(e) => setManualMSSV(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-sm flex items-center gap-1.5 shadow-md shadow-blue-600/20"
            >
              <Search className="w-4 h-4" /> Tra Cứu
            </button>
          </form>
        </div>
      ) : (
        /* CHẾ ĐỘ QUÉT QR WEBCAM THỰC TẾ */
        <div className="space-y-3">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <span className={`w-2 h-2 rounded-full ${isScanning && isActive ? 'bg-emerald-500 animate-ping' : 'bg-slate-400'}`}></span>
              <span className="text-slate-600 font-medium">
                {isScanning && isActive ? 'Đang tự động nhận diện QR qua camera...' : 'Tạm dừng quét QR'}
              </span>
            </div>
            {onResetScan && (
              <button
                onClick={onResetScan}
                className="text-blue-600 hover:text-blue-700 flex items-center gap-1 font-semibold"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Quét lượt mới
              </button>
            )}
          </div>
          <p className="text-[11px] text-slate-500 text-center">
            Đưa mã QR trên thẻ sinh viên vào giữa khung camera để đọc MSSV tự động.
          </p>
        </div>
      )}
    </div>
  );
}
