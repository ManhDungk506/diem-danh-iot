import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Camera,
  Upload,
  CheckCircle2,
  AlertCircle,
  Trash2,
  ShieldCheck,
  Sparkles,
  Image as ImageIcon,
  RefreshCw,
} from 'lucide-react';
import { studentService } from '../services/studentService';
import { extractErrorMessage } from '../utils/errorMapper';

export default function FaceRegistrationPanel({ student, onUpdated }) {
  const [mode, setMode] = useState('none'); // 'none' | 'upload' | 'webcam'
  const [appendMode, setAppendMode] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [webcamSnapshot, setWebcamSnapshot] = useState(null);
  const [qualityResult, setQualityResult] = useState(null);
  const [checkingQuality, setCheckingQuality] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [feedback, setFeedback] = useState(null); // { type: 'success' | 'error', text }
  const [refThumbUrls, setRefThumbUrls] = useState({});

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const thumbUrlsRef = useRef({});

  const refs = student?.reference_images || [];
  const refIdsKey = refs.map((r) => r.id).join(',');
  const hasFace = Boolean(student?.has_face_registered);
  const maxRefs = 3;

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopCamera();
      Object.values(thumbUrlsRef.current).forEach((u) => URL.revokeObjectURL(u));
      thumbUrlsRef.current = {};
    };
  }, [stopCamera]);

  useEffect(() => {
    let active = true;
    const loadThumbs = async () => {
      Object.values(thumbUrlsRef.current).forEach((u) => URL.revokeObjectURL(u));
      thumbUrlsRef.current = {};
      if (!student?.id || refs.length === 0) {
        if (active) setRefThumbUrls({});
        return;
      }
      const nextMap = {};
      await Promise.all(
        refs.map(async (r) => {
          try {
            const res = await studentService.fetchReferenceImageBlob(student.id, r.id);
            const url = URL.createObjectURL(res.data);
            nextMap[r.id] = url;
          } catch {
            // Bỏ qua nếu file ảnh cũ không còn trên ổ đĩa
          }
        })
      );
      if (!active) {
        Object.values(nextMap).forEach((u) => URL.revokeObjectURL(u));
        return;
      }
      thumbUrlsRef.current = nextMap;
      setRefThumbUrls(nextMap);
    };
    loadThumbs();
    return () => {
      active = false;
    };
  }, [student?.id, refIdsKey]);

  useEffect(() => {
    setAppendMode(hasFace && refs.length > 0 && refs.length < maxRefs);
  }, [hasFace, refs.length]);

  const resetDraft = () => {
    setSelectedFile(null);
    setPreviewUrl(null);
    setWebcamSnapshot(null);
    setQualityResult(null);
  };

  const startWebcam = async () => {
    setFeedback(null);
    resetDraft();
    setMode('webcam');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: 640, height: 480 },
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
    } catch {
      setFeedback({
        type: 'error',
        text: 'Không thể bật Webcam. Vui lòng cấp quyền camera hoặc dùng chế độ tải ảnh.',
      });
      setMode('none');
    }
  };

  const runQualityCheckUpload = async (file) => {
    setCheckingQuality(true);
    setQualityResult(null);
    try {
      const res = await studentService.previewFaceUpload(student.id, file);
      setQualityResult(res.data);
    } catch (err) {
      setFeedback({
        type: 'error',
        text: extractErrorMessage(err, 'Không kiểm tra được chất lượng ảnh.'),
      });
    } finally {
      setCheckingQuality(false);
    }
  };

  const runQualityCheckBase64 = async (b64) => {
    setCheckingQuality(true);
    setQualityResult(null);
    try {
      const res = await studentService.previewFaceBase64(student.id, b64);
      setQualityResult(res.data);
    } catch (err) {
      setFeedback({
        type: 'error',
        text: extractErrorMessage(err, 'Không kiểm tra được chất lượng ảnh webcam.'),
      });
    } finally {
      setCheckingQuality(false);
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    setFeedback(null);
    setQualityResult(null);
    const reader = new FileReader();
    reader.onloadend = () => setPreviewUrl(reader.result);
    reader.readAsDataURL(file);
    runQualityCheckUpload(file);
  };

  const handleSnapFromWebcam = () => {
    if (!videoRef.current) return;
    const canvas = document.createElement('canvas');
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    const b64 = canvas.toDataURL('image/jpeg', 0.92);
    setWebcamSnapshot(b64);
    setFeedback(null);
    runQualityCheckBase64(b64);
  };

  const handleSaveUpload = async () => {
    if (!selectedFile) return;
    setSubmitting(true);
    setFeedback(null);
    try {
      const res = await studentService.registerFaceUpload(student.id, selectedFile, appendMode);
      const count = res.data?.reference_count ?? 1;
      setFeedback({
        type: 'success',
        text: `Đã trích xuất YuNet + SFace và lưu thành công (tổng ${count} ảnh tham chiếu).`,
      });
      resetDraft();
      setMode('none');
      if (onUpdated) await onUpdated();
    } catch (err) {
      setFeedback({
        type: 'error',
        text: extractErrorMessage(err, 'Lỗi phân tích hoặc lưu ảnh khuôn mặt.'),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSaveWebcam = async () => {
    if (!webcamSnapshot) return;
    setSubmitting(true);
    setFeedback(null);
    try {
      const res = await studentService.registerFaceBase64(student.id, webcamSnapshot, appendMode);
      const count = res.data?.reference_count ?? 1;
      setFeedback({
        type: 'success',
        text: `Đã chụp & trích xuất SFace thành công (tổng ${count} ảnh tham chiếu).`,
      });
      stopCamera();
      resetDraft();
      setMode('none');
      if (onUpdated) await onUpdated();
    } catch (err) {
      setFeedback({
        type: 'error',
        text: extractErrorMessage(err, 'Lỗi trích xuất khuôn mặt từ ảnh webcam.'),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteAll = async () => {
    if (!window.confirm(`Xóa toàn bộ dữ liệu khuôn mặt sinh trắc học của ${student.full_name} (${student.mssv})?`)) {
      return;
    }
    setDeleting(true);
    setFeedback(null);
    try {
      await studentService.deleteFaceProfile(student.id);
      setFeedback({ type: 'success', text: 'Đã xóa toàn bộ dữ liệu khuôn mặt của sinh viên.' });
      if (onUpdated) await onUpdated();
    } catch (err) {
      setFeedback({ type: 'error', text: extractErrorMessage(err, 'Không xóa được dữ liệu khuôn mặt.') });
    } finally {
      setDeleting(false);
    }
  };

  const handleDeleteRef = async (refId) => {
    if (!window.confirm('Xóa ảnh tham chiếu này? Vector SFace sẽ được tính lại từ các ảnh còn lại.')) return;
    setDeleting(true);
    setFeedback(null);
    try {
      await studentService.deleteFaceReference(student.id, refId);
      setFeedback({ type: 'success', text: 'Đã xóa ảnh tham chiếu.' });
      if (onUpdated) await onUpdated();
    } catch (err) {
      setFeedback({ type: 'error', text: extractErrorMessage(err, 'Không xóa được ảnh tham chiếu.') });
    } finally {
      setDeleting(false);
    }
  };

  const qualityReadyToSave = Boolean(qualityResult?.quality_ok && qualityResult?.face_ok);

  return (
    <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2.5">
          <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-bold text-slate-800 text-sm">
              Hồ Sơ Khuôn Mặt AI (YuNet + SFace)
            </h3>
            <p className="text-xs text-slate-500">
              {hasFace
                ? `Đã đăng ký (${student.face_reference_count || 1}/${maxRefs} ảnh tham chiếu). Có thể thêm góc mặt hoặc thay thế.`
                : 'Chưa có vector khuôn mặt. Vui lòng chụp Webcam hoặc tải ảnh chân dung rõ nét.'}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              stopCamera();
              resetDraft();
              setFeedback(null);
              setMode(mode === 'upload' ? 'none' : 'upload');
            }}
            className="px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 font-medium text-xs flex items-center gap-1.5"
          >
            <Upload className="w-3.5 h-3.5 text-blue-600" />
            Tải ảnh từ máy
          </button>
          <button
            type="button"
            onClick={() => {
              if (mode === 'webcam') {
                stopCamera();
                setMode('none');
              } else {
                startWebcam();
              }
            }}
            className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center gap-1.5 shadow-sm shadow-blue-600/20"
          >
            <Camera className="w-3.5 h-3.5" />
            Chụp Webcam
          </button>
          {hasFace && (
            <button
              type="button"
              disabled={deleting}
              onClick={handleDeleteAll}
              className="px-3.5 py-2 rounded-xl border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 font-medium text-xs flex items-center gap-1.5 disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Xóa dữ liệu mặt
            </button>
          )}
        </div>
      </div>

      {feedback && (
        <div
          className={`p-3.5 rounded-2xl border flex items-center gap-2.5 text-xs ${
            feedback.type === 'success'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
              : 'bg-rose-50 border-rose-200 text-rose-700'
          }`}
        >
          {feedback.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 shrink-0" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Thư viện ảnh tham chiếu đã đăng ký */}
      {refs.length > 0 && (
        <div className="space-y-2">
          <div className="text-xs font-semibold text-slate-600 flex items-center gap-1.5">
            <ImageIcon className="w-3.5 h-3.5 text-blue-500" />
            Ảnh tham chiếu hiện có ({refs.length}/{maxRefs})
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {refs.map((r, idx) => (
              <div
                key={r.id}
                className="p-3 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-center gap-3"
              >
                {refThumbUrls[r.id] ? (
                  <img
                    src={refThumbUrls[r.id]}
                    alt={`Ảnh ${idx + 1}`}
                    className="w-14 h-14 rounded-xl object-cover border border-slate-200 shrink-0"
                  />
                ) : (
                  <div className="w-14 h-14 rounded-xl bg-slate-200 flex items-center justify-center text-slate-400 shrink-0">
                    <ImageIcon className="w-5 h-5" />
                  </div>
                )}
                <div className="min-w-0 flex-1 text-[11px] space-y-0.5">
                  <div className="font-bold text-slate-700 truncate">
                    Mẫu #{idx + 1} ({r.source_type === 'webcam' ? 'Webcam' : r.source_type === 'legacy' ? 'Đã lưu' : 'Upload'})
                  </div>
                  <div className="text-slate-500">
                    Nét: <span className="font-mono">{r.sharpness ?? '—'}</span> · Sáng:{' '}
                    <span className="font-mono">{r.brightness ?? '—'}</span>
                  </div>
                  <div className="text-slate-400">
                    {r.created_at ? new Date(r.created_at).toLocaleDateString('vi-VN') : ''}
                  </div>
                </div>
                <button
                  type="button"
                  disabled={deleting}
                  onClick={() => handleDeleteRef(r.id)}
                  title="Xóa ảnh mẫu này"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tùy chọn thêm góc mặt hoặc thay thế */}
      {mode !== 'none' && hasFace && (
        <div className="flex flex-wrap items-center gap-4 px-4 py-2.5 rounded-2xl bg-slate-50 border border-slate-200/80 text-xs">
          <span className="font-semibold text-slate-700">Chế độ lưu:</span>
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input
              type="radio"
              checked={!appendMode}
              onChange={() => setAppendMode(false)}
              className="text-blue-600"
            />
            <span>Thay thế ảnh cũ (lưu 1 mẫu mới)</span>
          </label>
          <label
            className={`inline-flex items-center gap-1.5 ${
              refs.length >= maxRefs ? 'opacity-40 cursor-not-allowed' : 'cursor-pointer'
            }`}
          >
            <input
              type="radio"
              checked={appendMode}
              disabled={refs.length >= maxRefs}
              onChange={() => setAppendMode(true)}
              className="text-blue-600"
            />
            <span>
              Thêm góc chụp tham chiếu ({refs.length}/{maxRefs})
            </span>
          </label>
        </div>
      )}

      {/* Kết quả kiểm tra chất lượng trước khi lưu */}
      {mode !== 'none' && (checkingQuality || qualityResult) && (
        <div
          className={`p-3.5 rounded-2xl border text-xs flex items-start gap-2.5 ${
            checkingQuality
              ? 'bg-blue-50 border-blue-200 text-blue-700'
              : qualityReadyToSave
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-amber-50 border-amber-200 text-amber-800'
          }`}
        >
          <Sparkles className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="space-y-1">
            {checkingQuality ? (
              <span>Đang kiểm tra chất lượng ảnh (độ nét, độ sáng) và phát hiện khuôn mặt YuNet...</span>
            ) : (
              <>
                <div className="font-semibold">{qualityResult.message}</div>
                <div className="text-[11px] opacity-90">
                  Kích thước: {qualityResult.width}×{qualityResult.height} · Độ nét:{' '}
                  <span className="font-mono">{qualityResult.blur_score}</span> (≥40) · Độ sáng:{' '}
                  <span className="font-mono">{qualityResult.brightness}</span> · Số mặt:{' '}
                  <span className="font-mono">{qualityResult.num_faces}</span>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Upload Mode */}
      {mode === 'upload' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-center">
          <div className="border-2 border-dashed border-slate-300 rounded-2xl p-6 text-center hover:border-blue-400 transition-colors">
            <Upload className="w-8 h-8 text-slate-400 mx-auto mb-2" />
            <p className="text-xs font-semibold text-slate-700">Chọn ảnh chân dung rõ mặt (JPG/PNG)</p>
            <p className="text-[11px] text-slate-400 mt-1">Không đeo khẩu trang/kính râm, đủ sáng, chính diện 1 người</p>
            <input
              type="file"
              accept="image/jpeg,image/png"
              onChange={handleFileChange}
              className="mt-3 text-xs text-slate-500 file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
            />
          </div>

          {previewUrl && (
            <div className="flex flex-col items-center p-4 bg-slate-50 rounded-2xl border border-slate-200/70">
              <img src={previewUrl} alt="Xem trước" className="w-40 h-40 object-cover rounded-xl shadow mb-3" />
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    resetDraft();
                    setMode('none');
                  }}
                  className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-medium text-slate-600"
                >
                  Hủy
                </button>
                <button
                  type="button"
                  onClick={handleSaveUpload}
                  disabled={submitting || checkingQuality || !qualityReadyToSave}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs shadow-sm disabled:opacity-50"
                >
                  {submitting ? 'Đang trích xuất...' : 'Lưu Hồ Sơ Khuôn Mặt'}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Webcam Mode */}
      {mode === 'webcam' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5 items-center">
          <div className="relative aspect-[4/3] bg-slate-900 rounded-2xl overflow-hidden border border-slate-700">
            <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
            <div className="absolute inset-0 border-2 border-dashed border-blue-400/70 rounded-full m-10 pointer-events-none" />
            <button
              type="button"
              onClick={handleSnapFromWebcam}
              className="absolute bottom-3 left-1/2 -translate-x-1/2 px-4 py-1.5 rounded-full bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs shadow-lg flex items-center gap-1.5"
            >
              <Camera className="w-3.5 h-3.5" /> Chụp Xem Trước
            </button>
          </div>

          {webcamSnapshot ? (
            <div className="flex flex-col items-center p-4 bg-slate-50 rounded-2xl border border-slate-200/70">
              <span className="text-xs font-semibold text-slate-600 mb-2">Ảnh vừa chụp từ Webcam</span>
              <img src={webcamSnapshot} alt="Snapshot" className="w-44 h-44 object-cover rounded-xl shadow mb-3" />
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setWebcamSnapshot(null);
                    setQualityResult(null);
                  }}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-medium text-slate-600 flex items-center gap-1"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Chụp Lại
                </button>
                <button
                  type="button"
                  onClick={handleSaveWebcam}
                  disabled={submitting || checkingQuality || !qualityReadyToSave}
                  className="px-4 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium shadow-sm disabled:opacity-50"
                >
                  {submitting ? 'Đang trích xuất...' : 'Xác Nhận & Lưu SFace'}
                </button>
              </div>
            </div>
          ) : (
            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200/70 text-center text-xs text-slate-500">
              Đặt khuôn mặt vào khung tròn giữa màn hình và nhấn <b>Chụp Xem Trước</b> để kiểm tra chất lượng YuNet trước khi lưu.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
