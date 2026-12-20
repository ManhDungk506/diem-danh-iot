import { useEffect, useRef, useState } from 'react';
import { ZoomIn } from 'lucide-react';
import { attendanceService } from '../services/attendanceService';
import ManagementDialog from './ManagementDialog';

export default function AttendancePhoto({ recordId, name, mssv, time }) {
  if (!recordId) {
    return <span className="text-xs text-slate-500">{time ? 'Chưa có ảnh' : '—'}</span>;
  }
  return <PhotoPreview key={recordId} recordId={recordId} name={name} mssv={mssv} time={time}/>;
}

function PhotoPreview({ recordId, name, mssv, time }) {
  const container = useRef(null);
  const [url, setUrl] = useState('');
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl;
    async function load() {
      try {
        const { data } = await attendanceService.getPhoto(recordId, controller.signal);
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(data);
        setUrl(objectUrl);
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      }
    }
    // Chỉ tải ảnh khi dòng sắp hiện trong vùng xem của danh sách.
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      load();
    }, { rootMargin: '120px' });
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [recordId]);

  const label = `Ảnh điểm danh của ${name || mssv}`;
  return (
    <div ref={container} className="flex justify-center">
      {failed ? <span className="text-xs text-rose-700">Lỗi tải ảnh</span> : url ? (
        <button type="button" aria-label={label} title="Phóng to ảnh điểm danh" onClick={() => setOpen(true)}
          className="relative h-12 w-16 cursor-zoom-in rounded-lg overflow-hidden bg-slate-100 hover:ring-2 hover:ring-blue-500">
          <img src={url} alt={label} onError={() => setFailed(true)} className="w-full h-full object-cover"/>
          <ZoomIn size={16} className="absolute right-0.5 bottom-0.5 rounded bg-black/55 p-0.5 text-white"/>
        </button>
      ) : <span className="block h-12 w-16 animate-pulse bg-slate-100 rounded-lg" aria-label="Đang tải ảnh"/>}
      {open && <ManagementDialog title="Ảnh điểm danh" onClose={() => setOpen(false)}>
        <div className="space-y-3 text-left text-sm">
          <div>
            <p className="font-semibold">{name} · {mssv}</p>
            <p className="text-slate-500">{new Date(time).toLocaleString('vi-VN')}</p>
          </div>
          <img src={url} alt={label} className="max-h-[65vh] w-full rounded-xl object-contain bg-slate-100"/>
        </div>
      </ManagementDialog>}
    </div>
  );
}
