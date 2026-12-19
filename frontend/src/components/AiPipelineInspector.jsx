import React, { useState, useEffect } from 'react';
import {
  CheckCircle2,
  XCircle,
  Clock,
  Maximize2,
  X,
  ImageOff,
  AlertTriangle,
  Cpu,
  ShieldCheck,
  Lightbulb,
  Stethoscope,
} from 'lucide-react';
import { deviceService } from '../services/deviceService';

const STAGE_LABEL = {
  receive_jpeg: 'Nhận JPEG',
  decode_image: 'Giải mã ảnh',
  quality_check: 'Kiểm tra chất lượng',
  face_detection: 'YuNet phát hiện mặt',
  face_alignment: 'Căn chỉnh khuôn mặt',
  embedding_extraction: 'SFace trích xuất vector',
  face_matching: 'So khớp vector',
  attendance_decision: 'Kết quả điểm danh',
};

function ProtectedImageBox({ apiUrl, alt, emptyText, onZoom }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    let createdUrl = null;
    if (!apiUrl) {
      setBlobUrl(null);
      return;
    }
    setLoading(true);
    deviceService
      .fetchApiImageBlob(apiUrl)
      .then((res) => {
        if (!active) return;
        createdUrl = URL.createObjectURL(res.data);
        setBlobUrl(createdUrl);
      })
      .catch(() => {
        if (active) setBlobUrl(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [apiUrl]);

  return (
    <div className="relative bg-slate-950 rounded-2xl border border-slate-200 overflow-hidden aspect-[4/3] flex items-center justify-center group">
      {loading ? (
        <span className="text-[11px] text-slate-400">Đang tải ảnh...</span>
      ) : blobUrl ? (
        <>
          <img src={blobUrl} alt={alt} className="w-full h-full object-contain" />
          {onZoom && (
            <button
              type="button"
              onClick={() => onZoom(blobUrl, alt)}
              title="Xem kích thước đầy đủ"
              className="absolute bottom-2 right-2 p-1.5 rounded-lg bg-slate-900/80 text-white opacity-90 hover:bg-blue-600 transition-colors"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          )}
        </>
      ) : (
        <div className="px-3 text-center space-y-1.5">
          <ImageOff className="w-6 h-6 text-slate-500 mx-auto" />
          <p className="text-[11px] text-slate-400 leading-snug">{emptyText}</p>
        </div>
      )}
    </div>
  );
}

export default function AiPipelineInspector({ data }) {
  const [zoomImg, setZoomImg] = useState(null);

  if (!data) return null;

  const steps = Array.isArray(data.pipeline_steps) ? data.pipeline_steps : [];
  const timings = data.step_timings_ms || {};
  const bbox = data.bbox;
  const landmarks = Array.isArray(data.landmarks) ? data.landmarks : [];
  const diag = data.diagnostic && data.diagnostic.ran ? data.diagnostic : null;
  const diagTimings = diag?.timings_ms || {};
  const thresholdEval = data.threshold_eval || null;
  const isSuccess = data.result_code === 'MATCH';

  const valOrPending = (val, fmt = (v) => String(v)) =>
    val !== null && val !== undefined ? fmt(val) : 'Chưa thực hiện';

  const activeConfidence = data.det_confidence ?? diag?.det_confidence ?? null;
  const activeScore = data.score ?? diag?.cosine_score ?? null;
  const blurThreshold = data.blur_threshold ?? 40;

  return (
    <div className="space-y-5">
      {/* Banner thông tin giao dịch & lần chụp */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2.5 text-xs">
        <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="text-[11px] text-slate-400 block">Sinh viên</span>
          <b className="text-slate-800 block truncate">{data.student_name || '—'}</b>
          <span className="font-mono text-[11px] text-blue-600">{data.mssv || '—'}</span>
        </div>

        <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="text-[11px] text-slate-400 block">Thiết bị / Phiên</span>
          <b className="font-mono text-slate-800 block truncate">{data.device_code || '—'}</b>
          <span className="text-[11px] text-slate-500">{data.session_code || '—'}</span>
        </div>

        <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="text-[11px] text-slate-400 block">Lần chụp / TX</span>
          <b className="text-slate-800 font-mono">
            Lần {data.attempt ?? data.attempt_number ?? 1}/{data.max_attempts ?? 3}
          </b>
          <span className="block font-mono text-[10px] text-slate-400 truncate" title={data.transaction_id || ''}>
            {data.transaction_id || '—'}
          </span>
        </div>

        <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="text-[11px] text-slate-400 block">Thời gian chụp</span>
          <b className="text-slate-800">
            {data.captured_at ? new Date(data.captured_at).toLocaleTimeString('vi-VN') : '—'}
          </b>
          <span className="block text-[10px] text-slate-400">
            {data.captured_at ? new Date(data.captured_at).toLocaleDateString('vi-VN') : ''}
          </span>
        </div>

        <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="text-[11px] text-slate-400 block">Kết quả nghiệp vụ</span>
          <span
            className={`inline-block mt-0.5 px-2 py-0.5 rounded-full font-mono text-[11px] font-bold border ${
              isSuccess
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-rose-50 text-rose-700 border-rose-200'
            }`}
          >
            {data.result_code || '—'}
          </span>
        </div>

        <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="text-[11px] text-slate-400 block">Bước dừng</span>
          <b className="text-slate-800">
            {isSuccess
              ? 'Hoàn tất'
              : data.stopped_stage
              ? STAGE_LABEL[data.stopped_stage] || data.stopped_stage
              : 'Không xác định'}
          </b>
          <span className="block text-[10px] text-slate-500">
            Tổng: {data.processing_time_ms != null ? `${data.processing_time_ms} ms` : '—'}
          </span>
        </div>
      </div>

      {/* Khối AI Diagnostic nếu ảnh dừng ở bước chất lượng nhưng vẫn chẩn đoán */}
      {diag && (
        <div className="p-3.5 rounded-2xl bg-indigo-50 border border-indigo-200 text-xs text-indigo-950 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <Stethoscope className="w-5 h-5 text-indigo-600 shrink-0 mt-0.5" />
            <div>
              <div className="font-bold text-indigo-900">
                Chế độ AI Diagnostic (Chỉ phân tích — KHÔNG chấm công)
              </div>
              <p className="text-[11px] text-indigo-800 mt-0.5">
                Dù ảnh dừng ở kiểm tra chất lượng, hệ thống vẫn chạy YuNet/SFace để chẩn đoán:{' '}
                <b>{diag.num_faces ?? 0} mặt</b>
                {diag.det_confidence != null ? ` (conf ${Number(diag.det_confidence).toFixed(4)})` : ''} ·{' '}
                {diag.cosine_score != null ? (
                  <>
                    SFace Cosine = <b className="font-mono">{Number(diag.cosine_score).toFixed(4)}</b> (
                    {diag.diagnostic_result_code})
                  </>
                ) : (
                  <span>Không tính được SFace ({diag.diagnostic_result_code || 'N/A'})</span>
                )}
              </p>
            </div>
          </div>
          {diag.cosine_score != null && (
            <span
              className={`px-2.5 py-1 rounded-full font-mono font-bold text-[11px] border self-start sm:self-center shrink-0 ${
                diag.would_match_at_048
                  ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                  : 'bg-rose-100 text-rose-800 border-rose-300'
              }`}
            >
              Diagnostic: {diag.diagnostic_result_code} ({Number(diag.cosine_score).toFixed(3)})
            </span>
          )}
        </div>
      )}

      {/* Đối chiếu 4 ảnh trực quan */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-700 flex items-center justify-between">
            <span>1. Ảnh gốc OV3660</span>
            <span className="text-[10px] font-mono text-slate-400">
              {data.width ? `${data.width}×${data.height}` : '—'} · {data.jpeg_bytes ? `${data.jpeg_bytes} B` : '—'}
            </span>
          </div>
          <ProtectedImageBox
            apiUrl={data.original_image_url}
            alt="1. Ảnh gốc ESP32 OV3660"
            emptyText="Chưa có ảnh JPEG gốc (có thể đang tắt lưu ảnh debug hoặc đã hết hạn 24h)."
            onZoom={(url, title) => setZoomImg({ url, title })}
          />
        </div>

        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-700 flex items-center justify-between">
            <span>2. YuNet BBox &amp; Landmarks</span>
            {activeConfidence != null && (
              <span className="text-[10px] font-mono text-blue-600">conf {Number(activeConfidence).toFixed(3)}</span>
            )}
          </div>
          <ProtectedImageBox
            apiUrl={data.annotated_image_url}
            alt="2. Ảnh YuNet Bounding Box & 5 Landmarks"
            emptyText={
              data.stopped_stage === 'quality_check' && !diag
                ? 'Chưa thực hiện YuNet vì ảnh dừng ở bước kiểm tra chất lượng.'
                : 'Không phát hiện được khuôn mặt để vẽ bounding box & 5 landmarks.'
            }
            onZoom={(url, title) => setZoomImg({ url, title })}
          />
        </div>

        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-700 flex items-center justify-between">
            <span>3. Khuôn mặt đã căn chỉnh</span>
            <span className="text-[10px] font-mono text-slate-400">112×112 SFace</span>
          </div>
          <ProtectedImageBox
            apiUrl={data.aligned_image_url}
            alt="3. Khuôn mặt đã căn chỉnh 112x112"
            emptyText="Chưa có ảnh căn chỉnh (chỉ tạo khi YuNet phát hiện đúng 1 khuôn mặt)."
            onZoom={(url, title) => setZoomImg({ url, title })}
          />
        </div>

        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-700 flex items-center justify-between">
            <span>4. Ảnh tham chiếu đăng ký</span>
            <span className="text-[10px] text-slate-400">{data.mssv || ''}</span>
          </div>
          <ProtectedImageBox
            apiUrl={data.reference_image_url}
            alt="4. Ảnh khuôn mặt tham chiếu sinh viên"
            emptyText="Sinh viên chưa có ảnh khuôn mặt lưu trên máy chủ."
            onZoom={(url, title) => setZoomImg({ url, title })}
          />
        </div>
      </div>

      {/* Pipeline 8 bước trực quan */}
      {steps.length > 0 && (
        <div className="space-y-2">
          <div className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
            <Cpu className="w-4 h-4 text-blue-600" />
            Tiến trình Pipeline AI (8 bước)
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {steps.map((st, idx) => {
              const hasDiagText = typeof st.detail === 'string' && st.detail.startsWith('[Diagnostic]');
              const badgeCls =
                st.status === 'success'
                  ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                  : st.status === 'failed'
                  ? 'bg-rose-50/80 border-rose-300 text-rose-900'
                  : hasDiagText
                  ? 'bg-indigo-50/70 border-indigo-200 text-indigo-900'
                  : 'bg-slate-50 border-slate-200 text-slate-500';
              return (
                <div key={st.key} className={`p-2.5 rounded-xl border text-xs ${badgeCls}`}>
                  <div className="flex items-center justify-between gap-1 mb-1">
                    <span className="font-bold text-[11px] truncate">
                      {idx + 1}. {st.label}
                    </span>
                    {st.status === 'success' ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                    ) : st.status === 'failed' ? (
                      <XCircle className="w-3.5 h-3.5 text-rose-600 shrink-0" />
                    ) : hasDiagText ? (
                      <Stethoscope className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                    ) : (
                      <Clock className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    )}
                  </div>
                  <div className="text-[11px] leading-snug">{st.detail}</div>
                  <div className="text-[10px] font-mono opacity-75 mt-1">
                    {st.status === 'pending' && !hasDiagText
                      ? 'Chưa thực hiện'
                      : st.duration_ms != null
                      ? `${st.duration_ms} ms`
                      : 'Đã thực hiện'}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Bảng thông số AI chi tiết */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-2.5">
          <div className="font-bold text-slate-700 flex items-center gap-1.5 border-b border-slate-200 pb-2">
            <ShieldCheck className="w-4 h-4 text-blue-600" />
            Thông số ảnh &amp; YuNet / SFace thực tế
          </div>
          <div className="grid grid-cols-2 gap-y-1.5 gap-x-3">
            <span className="text-slate-500">Kích thước / JPEG:</span>
            <span className="font-mono font-semibold text-slate-800">
              {data.width || 0}×{data.height || 0} px ({data.jpeg_bytes ?? 0} B)
            </span>

            <span className="text-slate-500">Độ nét toàn ảnh (ngưỡng ≥ {blurThreshold}):</span>
            <span
              className={`font-mono font-bold ${
                data.blur_score == null
                  ? 'text-slate-400'
                  : Number(data.blur_score) >= blurThreshold
                  ? 'text-emerald-700'
                  : 'text-rose-700'
              }`}
            >
              {valOrPending(data.blur_score, (v) => Number(v).toFixed(2))}
            </span>

            <span className="text-slate-500">Độ nét vùng mặt (ROI):</span>
            <span className="font-mono font-bold text-slate-800">
              {valOrPending(data.face_blur_score ?? diag?.face_blur_score, (v) => Number(v).toFixed(2))}
            </span>

            <span className="text-slate-500">Độ sáng ({data.min_brightness ?? 35}–{data.max_brightness ?? 235}):</span>
            <span className="font-mono font-semibold text-slate-800">
              {valOrPending(data.brightness, (v) => Number(v).toFixed(1))}
            </span>

            <span className="text-slate-500">Số mặt phát hiện (YuNet):</span>
            <span className="font-mono font-semibold text-slate-800">
              {diag ? `${diag.num_faces ?? 0} (Diagnostic)` : valOrPending(data.num_faces)}
            </span>

            <span className="text-slate-500">YuNet Confidence (ngưỡng ≥ 0.75):</span>
            <span className="font-mono font-semibold text-slate-800">
              {valOrPending(activeConfidence, (v) => Number(v).toFixed(4))}
            </span>

            <span className="text-slate-500">Bounding Box khuôn mặt:</span>
            <span className="font-mono text-slate-800">
              {bbox ? `x=${bbox.x}, y=${bbox.y}, ${bbox.width}×${bbox.height}` : 'Chưa thực hiện'}
            </span>

            <span className="text-slate-500">SFace Cosine Score:</span>
            <span
              className={`font-mono font-bold ${
                activeScore == null
                  ? 'text-slate-400'
                  : Number(activeScore) >= (data.match_threshold ?? 0.48)
                  ? 'text-emerald-700'
                  : 'text-rose-700'
              }`}
            >
              {valOrPending(
                activeScore,
                (v) =>
                  `${Number(v).toFixed(4)} (ngưỡng ${data.match_threshold ?? 0.48}${diag && data.score == null ? ' · Diag' : ''})`
              )}
            </span>

            <span className="text-slate-500">Landmarks phát hiện:</span>
            <span className="text-slate-700">
              {landmarks.length > 0 ? `${landmarks.length} điểm mốc (Mắt/Mũi/Miệng)` : 'Chưa thực hiện'}
            </span>
          </div>

          {thresholdEval && (
            <div className="pt-2 border-t border-slate-200 space-y-1">
              <div className="text-[11px] font-semibold text-slate-600">
                Đánh giá thực tế theo các mức ngưỡng độ nét (Toàn ảnh / Vùng mặt):
              </div>
              <div className="flex flex-wrap gap-1.5">
                {[8, 10, 15, 20, 40].map((t) => {
                  const ev = thresholdEval[String(t)];
                  if (!ev) return null;
                  const fPass = ev.full_pass;
                  const rPass = ev.face_pass;
                  return (
                    <span
                      key={t}
                      className={`px-2 py-0.5 rounded-lg font-mono text-[10px] border ${
                        fPass
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : rPass
                          ? 'bg-amber-50 text-amber-700 border-amber-200'
                          : 'bg-rose-50 text-rose-700 border-rose-200'
                      }`}
                    >
                      ≥{t}: {fPass ? 'Đạt' : 'Chưa'}{rPass != null ? ` / Mặt:${rPass ? 'Đạt' : 'Chưa'}` : ''}
                    </span>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-2.5">
          <div className="font-bold text-slate-700 flex items-center gap-1.5 border-b border-slate-200 pb-2">
            <Clock className="w-4 h-4 text-indigo-600" />
            Thời gian xử lý từng bước (ms)
          </div>
          <div className="grid grid-cols-3 gap-2 text-[11px]">
            {[
              ['Giải mã JPEG', timings.decode_ms],
              ['Kiểm tra nét/sáng', timings.quality_ms],
              ['YuNet Detect', timings.detect_ms ?? diagTimings.detect_ms],
              ['Align 5 điểm', timings.align_ms ?? diagTimings.align_ms],
              ['SFace Embed', timings.embed_ms ?? diagTimings.embed_ms],
              ['So khớp Cosine', timings.match_ms ?? diagTimings.match_ms],
            ].map(([label, val]) => (
              <div key={label} className="p-2 rounded-xl bg-white border border-slate-200/80">
                <div className="text-slate-400">{label}</div>
                <div className={`font-mono font-bold ${val != null ? 'text-slate-800' : 'text-slate-400'}`}>
                  {val != null ? `${val} ms` : 'Chưa thực hiện'}
                </div>
              </div>
            ))}
          </div>

          {data.failure_reason && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <div>
                <div className="font-bold">Nguyên nhân ({data.result_code}):</div>
                <div>{data.failure_reason}</div>
              </div>
            </div>
          )}

          {data.remediation && (
            <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-blue-900 flex items-start gap-2">
              <Lightbulb className="w-4 h-4 shrink-0 mt-0.5 text-blue-600" />
              <div>
                <div className="font-bold">Hướng dẫn khắc phục:</div>
                <div>{data.remediation}</div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Lightbox xem ảnh full-size */}
      {zoomImg && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/85 flex flex-col items-center justify-center p-6"
          onClick={() => setZoomImg(null)}
        >
          <div className="flex items-center justify-between w-full max-w-4xl mb-3 text-white">
            <span className="text-sm font-semibold">{zoomImg.title}</span>
            <button
              type="button"
              onClick={() => setZoomImg(null)}
              className="p-1.5 rounded-xl bg-slate-800 hover:bg-slate-700"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
          <img
            src={zoomImg.url}
            alt={zoomImg.title}
            onClick={(e) => e.stopPropagation()}
            className="max-w-4xl max-h-[82vh] rounded-2xl border border-slate-700 object-contain shadow-2xl"
          />
        </div>
      )}
    </div>
  );
}
