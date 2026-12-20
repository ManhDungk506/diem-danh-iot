import { useEffect, useState } from 'react';
import { CreditCard, LoaderCircle, Upload } from 'lucide-react';
import { studentService } from '../services/studentService';
import { errorText } from '../services/scheduleUtils';
import ManagementDialog from './ManagementDialog';

const progress = {
  waiting: 'Đang kết nối với ESP32…',
  ready: 'Đặt thẻ trắng lên RC522',
  writing: 'Đang ghi và kiểm tra MSSV…',
};

export function CardIssueDialog({ student, initialJob, onClose, onSuccess }) {
  const [job, setJob] = useState(initialJob);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const running = Boolean(progress[job.status]);

  useEffect(() => {
    if (!running || busy) return;
    let live = true;
    let timer;
    async function poll() {
      try {
        const { data } = await studentService.getCardIssue(job.request_id);
        if (!live) return;
        if (data.status === 'completed') {
          onSuccess(data.card_uid);
          return;
        }
        setJob(data);
        setError('');
        if (!progress[data.status]) return;
      } catch (err) {
        if (!live) return;
        setError(errorText(err));
        if (err.response?.status === 404) {
          setJob(previous => ({ ...previous, status: 'failed' }));
          return;
        }
      }
      timer = setTimeout(poll, 1000);
    }
    timer = setTimeout(poll, 700);
    return () => { live = false; clearTimeout(timer); };
  }, [job.request_id, running, busy, onSuccess]);

  async function cancel() {
    if (busy || job.status === 'writing') return;
    if (!running) return onClose();
    setBusy(true);
    try {
      const { data } = await studentService.cancelCardIssue(job.request_id);
      if (data.status === 'completed') onSuccess(data.card_uid);
      else if (data.status === 'writing') setJob(data);
      else onClose();
    } catch (err) {
      if (err.response?.status === 404) onClose();
      else setError(errorText(err));
    } finally { setBusy(false); }
  }

  return (
    <ManagementDialog title="Cấp thẻ sinh viên" onClose={cancel}>
      <div className="space-y-4 text-sm">
        <p className="font-semibold">{student.full_name} · {student.mssv}</p>
        {running ? (
          <div className="rounded-xl p-5 bg-blue-50 text-blue-900 space-y-3" role="status">
            <CreditCard size={34}/>
            <p className="font-semibold">{progress[job.status]}</p>
            <p>{job.status === 'waiting'
              ? 'Chờ màn hình ESP32 hiện đúng MSSV trước khi đặt thẻ. Kiểm tra Wi-Fi và firmware nếu chờ lâu.'
              : 'Giữ thẻ MIFARE Classic trên đầu đọc đến khi có kết quả. Không dùng thẻ đã chứa dữ liệu.'}</p>
            <p className="text-xs">{job.reader} · Còn {job.remaining} giây</p>
          </div>
        ) : <p className="error" role="alert">{job.message || 'Không cấp được thẻ. Vui lòng thử lại.'}</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <div className="flex justify-end gap-2">
          {error && running && <button className="btn" onClick={onClose}>Đóng cửa sổ</button>}
          <button className="btn" disabled={busy || job.status === 'writing'} onClick={cancel}>
            {running ? 'Hủy cấp thẻ' : 'Đóng'}
          </button>
        </div>
      </div>
    </ManagementDialog>
  );
}

export function FaceUploadDialog({ student, onClose, onSuccess }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  function choose(event) {
    const image = event.target.files?.[0];
    setFile(image);
    setPreview(image ? URL.createObjectURL(image) : '');
    setError('');
  }

  async function upload() {
    if (!file || busy) return;
    setBusy(true);
    setError('');
    try {
      await studentService.registerFaceUpload(student.id, file);
      onSuccess();
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }

  return (
    <ManagementDialog title="Thêm khuôn mặt" onClose={() => { if (!busy) onClose(); }}>
      <div className="space-y-4 text-sm">
        <p className="font-semibold">{student.full_name} · {student.mssv}</p>
        <label className="field">Chọn ảnh JPG hoặc PNG có một khuôn mặt rõ nét
          <input type="file" accept="image/jpeg,image/png" disabled={busy} onChange={choose}
            className="control file:mr-3 file:text-blue-700 file:font-semibold"/>
        </label>
        {preview && <img src={preview} className="max-h-56 object-contain rounded-xl mx-auto" alt="Ảnh đăng ký khuôn mặt"/>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn primary w-full" onClick={upload} disabled={!file || busy}>
          {busy ? <LoaderCircle size={16} className="animate-spin"/> : <Upload size={16}/>}
          {busy ? 'Đang xác minh ảnh…' : 'Lưu khuôn mặt'}
        </button>
      </div>
    </ManagementDialog>
  );
}
