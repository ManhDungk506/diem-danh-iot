import { useEffect, useRef, useState } from 'react';
import { ZoomIn } from 'lucide-react';
import ManagementDialog from './ManagementDialog';

export default function StudentPhoto({ photoId, getPhoto, title, name, mssv, time, compact = false }) {
  const container = useRef(null);
  const [url, setUrl] = useState('');
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl;
    async function load() {
      try {
        const { data } = await getPhoto(photoId, controller.signal);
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
  }, [photoId, getPhoto]);

  const label = `${title} của ${name || mssv}`;
  const size = compact ? 'h-12 w-16' : 'h-40 w-40';
  return (
    <div ref={container} className="flex justify-center">
      {failed ? <span className="text-xs text-rose-700">Không thể tải ảnh</span> : url ? (
        <button type="button" aria-label={label} title="Phóng to ảnh" onClick={() => setOpen(true)}
          className={`relative ${size} cursor-zoom-in rounded-lg overflow-hidden bg-slate-100 hover:ring-2 hover:ring-blue-500`}>
          <img src={url} alt={label} onError={() => setFailed(true)} className={`w-full h-full ${compact ? 'object-cover' : 'object-contain'}`}/>
          <ZoomIn size={16} className="absolute right-0.5 bottom-0.5 rounded bg-black/55 p-0.5 text-white"/>
        </button>
      ) : <span className={`block ${size} animate-pulse bg-slate-100 rounded-lg`} aria-label="Đang tải ảnh"/>}
      {open && <ManagementDialog title={title} onClose={() => setOpen(false)}>
        <div className="space-y-3 text-left text-sm">
          <div>
            <p className="font-semibold">{name} · {mssv}</p>
            {time && <p className="text-slate-500">{new Date(time).toLocaleString('vi-VN')}</p>}
          </div>
          <img src={url} alt={label} className="max-h-[65vh] w-full rounded-xl object-contain bg-slate-100"/>
        </div>
      </ManagementDialog>}
    </div>
  );
}
