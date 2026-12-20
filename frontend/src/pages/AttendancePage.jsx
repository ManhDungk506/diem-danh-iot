import React, { useState, useEffect, useRef } from 'react';
import { 
  Camera, 
  UserCheck, 
  CalendarDays, 
  RefreshCw, 
  CheckCircle2, 
  Timer
} from 'lucide-react';
import { useWebcam } from '../hooks/useWebcam';
import { useBuzzer } from '../hooks/useBuzzer';
import { sessionService } from '../services/sessionService';
import { attendanceService } from '../services/attendanceService';
import CameraPreview from '../components/CameraPreview';
import QRScanner from '../components/QRScanner';
import AttendanceResult from '../components/AttendanceResult';
import AttendancePhoto from '../components/AttendancePhoto';
import LCDSimulator from '../components/LCDSimulator';

export default function AttendancePage() {
  const { videoRef, isActive, error: cameraError, startCamera, stopCamera, captureFrame } = useWebcam();
  const { playSuccessBeep, playErrorBeep } = useBuzzer();

  // Danh sách buổi học và buổi học đang chọn
  const [sessions, setSessions] = useState([]);
  const [selectedSessionId, setSelectedSessionId] = useState(() => new URLSearchParams(window.location.search).get('session') || '');
  const currentSession = useRef(selectedSessionId);
  const [loadingSessions, setLoadingSessions] = useState(true);

  // Trạng thái luồng điểm danh:
  // 'IDLE' -> 'QR_SCANNED' (đếm ngược chuẩn bị chụp) -> 'VERIFYING_AI' -> 'FINISHED'
  const [step, setStep] = useState('IDLE');
  const [isScanningQR, setIsScanningQR] = useState(true);
  const [currentMssv, setCurrentMssv] = useState('');
  const [studentInfo, setStudentInfo] = useState(null);
  const [verificationResult, setVerificationResult] = useState(null);
  const [history, setHistory] = useState(null);
  const attendanceHistory = history?.id === selectedSessionId ? history.data : [];
  const [guideMessage, setGuideMessage] = useState('Đưa mã QR trên thẻ vào giữa khung camera để đọc MSSV');

  // Đếm ngược chụp ảnh khuôn mặt
  const [countdown, setCountdown] = useState(null);
  const countdownTimerRef = useRef(null);

  // Trạng thái màn hình LCD và LED
  const [lcdState, setLcdState] = useState({
    lcd_line1: '-- THIET BI SAN SANG --',
    lcd_line2: 'DUA THE QR VAO CAMERA',
    lcd_line3: 'WEBCAM DANG HOAT DONG',
    lcd_line4: 'HE THONG DIEM DANH IOT',
    led_color: 'off',
    buzzer_action: 'none'
  });

  // Dọn dẹp timer đếm ngược
  const clearCountdown = () => {
    if (countdownTimerRef.current) {
      clearInterval(countdownTimerRef.current);
      countdownTimerRef.current = null;
    }
    setCountdown(null);
  };

  // Bắt đầu đếm ngược 3 giây trước khi chụp khuôn mặt
  const startFaceCaptureCountdown = (mssv) => {
    clearCountdown();
    setStep('QR_SCANNED');
    setCountdown(3);
    setGuideMessage(`Đã nhận diện ${mssv}! Vui lòng hạ thẻ xuống, nhìn thẳng vào camera (Chụp sau 3s)...`);

    setLcdState({
      lcd_line1: '-- XAC NHAN MSSV --',
      lcd_line2: `MSSV: ${mssv}`,
      lcd_line3: 'CHUAN BI CHUP MAT',
      lcd_line4: 'DEM NGUOC: 3S...',
      led_color: 'yellow',
      buzzer_action: 'none'
    });

    let currentSec = 3;
    countdownTimerRef.current = setInterval(() => {
      currentSec -= 1;
      if (currentSec > 0) {
        setCountdown(currentSec);
        setGuideMessage(`Hạ thẻ xuống & nhìn thẳng vào camera (Chụp sau ${currentSec}s)...`);
        setLcdState(prev => ({
          ...prev,
          lcd_line4: `DEM NGUOC: ${currentSec}S...`
        }));
      } else {
        clearCountdown();
        executeFaceVerification(mssv);
      }
    }, 1000);
  };

  // BƯỚC 1: Xử lý khi đọc được QR Code từ webcam hoặc nhập thử nghiệm
  const handleQRDetected = async (rawMssv) => {
    if (!selectedSessionId || !rawMssv || step !== 'IDLE') return;

    setIsScanningQR(false); // Tạm dừng quét lặp
    setCurrentMssv(rawMssv);
    setGuideMessage('Đang kiểm tra tính hợp lệ của MSSV trong cơ sở dữ liệu...');

    try {
      const res = await attendanceService.validateQR(rawMssv, selectedSessionId);
      if (selectedSessionId !== currentSession.current) return;
      const valData = res.data;

      if (!valData.is_valid) {
        // Lỗi: MSSV không hợp lệ hoặc không thuộc buổi học hoặc đã điểm danh
        const failResult = {
          success: false,
          result_code: valData.is_already_attended ? 'ALREADY_ATTENDED' : 'INVALID_QR_OR_STUDENT',
          mssv: rawMssv,
          student_name: valData.student_name,
          failure_reason: valData.message,
          processing_time_ms: 12.5,
          remaining_attempts: 3
        };
        setVerificationResult(failResult);
        playErrorBeep();

        setLcdState({
          lcd_line1: valData.is_already_attended ? '-- DA DIEM DANH --' : '-- LOI THE/MSSV --',
          lcd_line2: `MSSV: ${rawMssv}`,
          lcd_line3: (valData.student_name || 'KHONG HOP LE').substring(0, 20),
          lcd_line4: 'VUI LONG KIEM TRA',
          led_color: valData.is_already_attended ? 'yellow' : 'red',
          buzzer_action: 'error_beep'
        });

        setStep('FINISHED');
        return;
      }

      // QR hợp lệ -> Lưu thông tin sinh viên và bắt đầu đếm ngược 3 giây
      setStudentInfo(valData);
      startFaceCaptureCountdown(valData.mssv);

    } catch (err) {
      console.error('Lỗi xác thực QR:', err);
      playErrorBeep();
      setStep('FINISHED');
      setVerificationResult({
        success: false,
        result_code: 'API_ERROR',
        mssv: rawMssv,
        failure_reason: err.response?.data?.detail?.message || 'Không thể kết nối đến máy chủ backend.',
        processing_time_ms: 0,
        remaining_attempts: 3
      });
    }
  };

  // BƯỚC 2: Chụp ảnh trực tiếp từ webcam và gửi lên AI backend xác minh
  const executeFaceVerification = async (mssvToVerify) => {
    clearCountdown();
    const targetMssv = mssvToVerify || currentMssv;
    if (!targetMssv || !selectedSessionId) return;

    setStep('VERIFYING_AI');
    setGuideMessage('Mô hình AI đang kiểm tra chất lượng ảnh và so khớp khuôn mặt...');

    const imageBase64 = captureFrame();
    if (!imageBase64) {
      playErrorBeep();
      setStep('FINISHED');
      setVerificationResult({
        success: false,
        result_code: 'WEBCAM_ERROR',
        mssv: targetMssv,
        failure_reason: 'Không lấy được hình ảnh từ webcam máy tính.',
        processing_time_ms: 0,
        remaining_attempts: 3
      });
      return;
    }

    try {
      const verifyRes = await attendanceService.verifyAttendance({
        mssv: targetMssv,
        sessionId: selectedSessionId,
        imageBase64: imageBase64,
        deviceCode: 'DEV_WEBCAM_01'
      });

      if (selectedSessionId !== currentSession.current) return;
      const outcome = verifyRes.data;
      setVerificationResult(outcome);
      setLcdState(outcome.device_state);

      if (outcome.success) {
        playSuccessBeep();
        setGuideMessage(`Điểm danh thành công cho ${outcome.student_name}!`);
        fetchSessionAttendance(selectedSessionId);
      } else {
        playErrorBeep();
        setGuideMessage(`Xác minh không thành công: ${outcome.failure_reason}`);
      }

      setStep('FINISHED');

    } catch (err) {
      console.error('Lỗi xác minh AI:', err);
      playErrorBeep();
      setStep('FINISHED');
      setVerificationResult({
        success: false,
        result_code: 'BACKEND_ERROR',
        mssv: targetMssv,
        failure_reason: err.response?.data?.detail?.message || 'Lỗi xử lý xác minh trên máy chủ.',
        processing_time_ms: 0,
        remaining_attempts: 3
      });
    }
  };

  // HÀNH ĐỘNG 1: Thử lại chụp khuôn mặt (KHÔNG CẦN QUÉT LẠI QR)
  const handleRetryFaceCapture = () => {
    if (!currentMssv) {
      resetWorkflow();
      return;
    }
    setVerificationResult(null);
    startFaceCaptureCountdown(currentMssv);
  };

  // HÀNH ĐỘNG 2: Bắt đầu lượt quét mới hoàn toàn (Quét thẻ QR khác)
  const resetWorkflow = () => {
    clearCountdown();
    setStep('IDLE');
    setIsScanningQR(true);
    setCurrentMssv('');
    setStudentInfo(null);
    setVerificationResult(null);
    setGuideMessage('Đưa mã QR trên thẻ vào giữa khung camera để đọc MSSV');
    setLcdState({
      lcd_line1: '-- THIET BI SAN SANG --',
      lcd_line2: 'DUA THE QR VAO CAMERA',
      lcd_line3: 'WEBCAM DANG HOAT DONG',
      lcd_line4: 'HE THONG DIEM DANH IOT',
      led_color: 'off',
      buzzer_action: 'none'
    });
  };

  // Tải danh sách buổi học
  const fetchActiveSessions = async () => {
    try {
      const res = await sessionService.getSessions({ status: 'active' });
      setSessions(res.data);
      const next = res.data.some(s => String(s.id) === currentSession.current)
        ? currentSession.current : String(res.data[0]?.id || '');
      if (next !== currentSession.current) {
        currentSession.current = next;
        setSelectedSessionId(next);
        resetWorkflow();
      }
    } catch (err) {
      console.error('Lỗi nạp danh sách buổi học:', err);
    } finally {
      setLoadingSessions(false);
    }
  };

  // Tải danh sách đã điểm danh trong buổi học được chọn
  const fetchSessionAttendance = async (sessionId) => {
    if (!sessionId) return;
    try {
      const res = await attendanceService.getSessionAttendance(sessionId);
      setHistory({ id: sessionId, data: res.data });
    } catch (err) {
      console.error('Lỗi tải danh sách điểm danh:', err);
    }
  };

  useEffect(() => {
    fetchActiveSessions();
    const timer = setInterval(fetchActiveSessions, 5000);
    startCamera();
    return () => {
      clearInterval(timer);
      if (countdownTimerRef.current) clearInterval(countdownTimerRef.current);
    };
  }, [startCamera]);

  useEffect(() => {
    if (selectedSessionId) {
      fetchSessionAttendance(selectedSessionId);
      const timer = setInterval(() => fetchSessionAttendance(selectedSessionId), 5000);
      return () => clearInterval(timer);
    }
  }, [selectedSessionId]);

  const selectedSession = sessions.find(s => String(s.id) === String(selectedSessionId));

  return (
    <div className="space-y-6">
      {/* Thanh chọn buổi học và trạng thái */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <CalendarDays className="w-5 h-5 text-blue-600" />
            <h2 className="text-xl font-bold text-slate-800">Trạm Điểm Danh Tự Động (QR + AI Face + IoT)</h2>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Quy trình: Quét QR &rarr; Chuẩn bị 3s &rarr; Chụp khuôn mặt &rarr; AI đối chiếu (SFace) &rarr; Ghi nhận điểm danh
          </p>
        </div>

        <div className="flex items-center gap-3 min-w-0">
          <label className="text-xs font-semibold text-slate-600 shrink-0">Chọn Buổi học:</label>
          <select
            disabled={!sessions.length || step === "QR_SCANNED" || step === "VERIFYING_AI"}
            value={selectedSessionId}
            onChange={(e) => {
              currentSession.current = e.target.value;
              setSelectedSessionId(e.target.value);
              resetWorkflow();
            }}
            className="min-w-0 max-w-xs px-3.5 py-2 rounded-xl border border-slate-300 text-xs font-medium bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 text-slate-700"
          >
            {!sessions.length && <option value="">{loadingSessions ? "Đang tải…" : "Chưa có buổi mở điểm danh"}</option>}
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>
                [{s.class_code}] {s.subject_name}
              </option>
            ))}
          </select>

          {selectedSession && (
            <span className={`px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider ${
              selectedSession.status === 'active' 
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' 
                : 'bg-slate-100 text-slate-600 border border-slate-200'
            }`}>
              {selectedSession.status === 'active' ? 'ĐANG MỞ' : 'ĐÃ ĐÓNG'}
            </span>
          )}
        </div>
      </div>

      {/* Vùng làm việc chính: 2 Cột */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* CỘT TRÁI (7 phần): Camera và Bộ đọc QR */}
        <div className="lg:col-span-7 space-y-5">
          {/* Khung hiển thị Camera với Countdown Overlay */}
          <CameraPreview
            videoRef={videoRef}
            isActive={isActive}
            error={cameraError}
            mode={step === 'IDLE' ? 'qr' : 'attendance'}
            onToggleCamera={isActive ? stopCamera : startCamera}
            guideText={selectedSession ? guideMessage : 'Chờ buổi học mở điểm danh'}
            countdown={countdown}
          />

          {/* Dải điều khiển trong lúc đếm ngược chuẩn bị chụp khuôn mặt */}
          {step === 'QR_SCANNED' && (
            <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 flex flex-col sm:flex-row items-center justify-between gap-3 shadow-sm animate-fade-in">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center font-bold text-sm shrink-0">
                  <Timer className="w-5 h-5 animate-spin" />
                </div>
                <div>
                  <p className="font-bold text-xs text-blue-900">
                    Sinh viên: {studentInfo?.student_name || currentMssv} ({currentMssv})
                  </p>
                  <p className="text-[11px] text-blue-700">
                    Hạ thẻ QR xuống, chỉnh tư thế nhìn thẳng vào camera (Chụp sau: <span className="font-bold text-blue-950 font-mono text-sm">{countdown}s</span>)
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 w-full sm:w-auto">
                <button
                  onClick={() => executeFaceVerification()}
                  className="flex-1 sm:flex-initial px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-md shadow-blue-600/30 transition-all"
                >
                  <Camera className="w-3.5 h-3.5" /> Chụp Ngay
                </button>
                <button
                  onClick={resetWorkflow}
                  className="px-3 py-2 rounded-xl bg-white hover:bg-slate-100 text-slate-600 font-medium text-xs border border-slate-200 transition-all"
                >
                  Hủy
                </button>
              </div>
            </div>
          )}

          {/* Bộ điều khiển Quét QR Code & Nhập thử nghiệm */}
          {selectedSession && <QRScanner
            videoRef={videoRef}
            isActive={isActive}
            isScanning={isScanningQR && step === 'IDLE'}
            onScanSuccess={handleQRDetected}
            onResetScan={resetWorkflow}
          />}
        </div>

        {/* CỘT PHẢI (5 phần): Kết quả, Mô phỏng IoT LCD và Lịch sử */}
        <div className="lg:col-span-5 space-y-5">
          {/* Mô phỏng LCD & LED IoT */}
          <LCDSimulator lcdState={step !== 'IDLE' ? lcdState : {
            ...lcdState,
            lcd_line1: selectedSession ? 'SẴN SÀNG QUÉT THẺ' : 'CHỜ BUỔI HỌC',
            lcd_line2: selectedSession?.class_code || '',
            lcd_line3: selectedSession?.subject_name || '',
            lcd_line4: selectedSession ? 'Đến ' + selectedSession.closes_at.slice(11, 16) : '',
          }} />

          {/* Kết quả xác minh chi tiết kèm nút THỬ LẠI KHUÔN MẶT NGAY LẬP TỨC */}
          {verificationResult ? (
            <AttendanceResult
              result={verificationResult}
              onReset={resetWorkflow}
              onRetryFace={handleRetryFaceCapture}
            />
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 text-center text-slate-400">
              <UserCheck className="w-10 h-10 mx-auto text-slate-300 mb-2" />
              <p className="text-xs font-medium text-slate-600">{selectedSession ? selectedSession.class_name + ' · ' + selectedSession.subject_name : 'Chưa có buổi mở điểm danh'}</p>
              <p className="text-[11px] text-slate-400 mt-1">
                {selectedSession ? 'Quét mã QR thẻ sinh viên để bắt đầu quy trình nhận diện.' : 'Trạm sẽ tự cập nhật theo thời khóa biểu.'}
              </p>
            </div>
          )}

          {/* Lịch sử điểm danh buổi học hiện tại */}
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="flex items-center justify-between mb-3 border-b border-slate-100 pb-2">
              <span className="font-bold text-xs text-slate-700">
                Đã Điểm Danh ({attendanceHistory.length})
              </span>
              <button
                onClick={() => fetchSessionAttendance(selectedSessionId)}
                className="text-[11px] text-blue-600 hover:underline flex items-center gap-1"
              >
                <RefreshCw className="w-3 h-3" /> Cập nhật
              </button>
            </div>

            <div className="max-h-48 overflow-y-auto divide-y divide-slate-100 text-xs">
              {attendanceHistory.length > 0 ? (
                attendanceHistory.map((rec) => (
                  <div key={rec.id} className="py-2 flex items-center gap-3">
                    <div className="flex-1">
                      <div className="font-semibold text-slate-800">{rec.student_name}</div>
                      <div className="font-mono text-[10px] text-slate-500">{rec.mssv}</div>
                    </div>
                    <div className="text-right">
                      <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                        <CheckCircle2 className="w-2.5 h-2.5" /> Có mặt
                      </span>
                      <div className="text-[10px] text-slate-400 font-mono mt-0.5">
                        {new Date(rec.attendance_time).toLocaleTimeString('vi-VN')}
                      </div>
                    </div>
                    <AttendancePhoto recordId={rec.has_photo && rec.id} name={rec.student_name} mssv={rec.mssv} time={rec.attendance_time}/>
                  </div>
                ))
              ) : (
                <div className="text-center py-6 text-slate-400 text-xs">
                  Chưa có sinh viên nào điểm danh trong buổi học này.
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
