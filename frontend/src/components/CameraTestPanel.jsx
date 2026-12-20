import { useEffect, useState } from 'react';
import { Camera, ChevronLeft, ChevronRight, Play, Square, Trash2, ZoomIn } from 'lucide-react';
import api from '../services/api';
import { errorText } from '../services/scheduleUtils';
import ManagementDialog from './ManagementDialog';

function TestImage({ id, large = false }) {
  const [url, setUrl] = useState('');
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let src;
    api.get(`/camera-tests/photos/${id}`, { responseType: 'blob', signal: controller.signal })
      .then(({ data }) => {
        if (controller.signal.aborted) return;
        src = URL.createObjectURL(data);
        setUrl(src);
      })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => {
      controller.abort();
      if (src) URL.revokeObjectURL(src);
    };
  }, [id]);
  return url ? <img src={url} alt="Ảnh chụp từ ESP32"
    className={large ? 'w-full max-h-[60vh] object-contain rounded-lg' : 'w-full aspect-[4/3] object-contain'}/>
    : <span className="grid aspect-[4/3] place-items-center text-xs text-slate-500">{error ? 'Không tải được ảnh' : 'Đang tải…'}</span>;
}

const timestamp = photo => new Date(photo.captured_at).toLocaleString('vi-VN');

export default function CameraTestPanel() {
  const [data, setData] = useState(null);
  const [pages, setPages] = useState([]);
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [loadError, setLoadError] = useState('');
  const before = pages.at(-1);
  const active = data?.active;
  const photos = data?.photos || [];

  useEffect(() => {
    if (busy) return;
    const controller = new AbortController();
    let timer;
    async function refresh() {
      try {
        const res = await api.get('/camera-tests', { params: { before }, signal: controller.signal });
        if (controller.signal.aborted) return;
        setData(res.data);
        setLoadError('');
      } catch (err) {
        if (!controller.signal.aborted) setLoadError(errorText(err));
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(refresh, active ? 2000 : 15000);
      }
    }
    refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [before, active, busy]);

  async function change(action) {
    if (action === 'delete' && !window.confirm('Xóa vĩnh viễn ảnh test này?')) return;
    setBusy(true);
    setError('');
    try {
      if (action === 'delete') {
        await api.delete(`/camera-tests/photos/${selected.id}`);
        setSelected(null);
        if (photos.length === 1 && before) setPages(p => p.slice(0, -1));
      } else {
        const res = await api.post('/camera-tests/' + action);
        setData(prev => ({ ...prev, ...res.data }));
        setPages([]);
      }
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }

  const remaining = data?.remaining || 0;
  const duration = Math.floor(remaining / 60) + ':' + String(remaining % 60).padStart(2, '0');
  return (
    <section className="panel p-5 space-y-4" aria-label="Test ảnh">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Camera size={19} className="text-blue-600"/>
            <h3 className="font-bold">Test ảnh</h3>
            {active && <span className="rounded-full bg-blue-50 text-blue-700 px-2 py-1 text-xs font-semibold tabular-nums">
              {data.ready ? 'Sẵn sàng' : 'Đang chờ ESP32'} · {duration}
            </span>}
          </div>
          <p className="text-sm text-slate-500 mt-1">
            {active ? 'Chờ màn hình hiện TEST ẢNH rồi quét thẻ. Mỗi lần quét lưu một ảnh, kể cả ảnh mờ.'
              : 'Bật trong 5 phút để thử camera ESP32. Đầu đọc sẽ tạm ngừng điểm danh và cấp thẻ trong lúc test.'}
          </p>
        </div>
        <button disabled={!data || busy} className={active ? 'btn text-rose-700' : 'btn primary'}
          onClick={() => change(active ? 'stop' : 'start')}>
          {active ? <><Square size={15}/>Dừng test</> : <><Play size={15}/>Bật test ảnh</>}
        </button>
      </div>
      {(error || loadError) && <p role="alert" className="error">{error || loadError}</p>}
      {data && !photos.length && <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
        {active ? 'Ảnh sẽ tự hiện tại đây sau khi quét thẻ.' : 'Chưa có ảnh test.'}
      </p>}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3">
        {photos.map((photo, i) => (
          <button key={photo.id} onClick={() => setSelected(photo)} title="Xem ảnh gốc"
            className="rounded-xl border border-slate-200 text-left overflow-hidden cursor-zoom-in hover:border-blue-500">
            <div className="relative bg-slate-100">
              <TestImage id={photo.id}/>
              {!before && i === 0 && <span className="absolute top-2 left-2 bg-blue-600 text-white rounded px-1.5 py-0.5 text-[10px]">Mới nhất</span>}
              <ZoomIn size={20} className="absolute bottom-2 right-2 bg-black/50 rounded p-0.5 text-white"/>
            </div>
            <div className="p-2 text-xs space-y-1">
              <p className="font-semibold">{photo.mssv || 'Thẻ chưa đăng ký'}</p>
              <p className="text-slate-500">{timestamp(photo)}</p>
              <p>Độ nét {photo.sharpness}</p>
            </div>
          </button>
        ))}
      </div>
      {(before || data?.more) && <div className="flex justify-end items-center gap-2">
        {before && <button className="btn" onClick={() => setPages([])}>Mới nhất</button>}
        <button className="btn" disabled={!before} onClick={() => setPages(p => p.slice(0, -1))}><ChevronLeft size={14}/>Mới hơn</button>
        <button className="btn" disabled={!data.more} onClick={() => setPages(p => [...p, photos.at(-1).id])}>Cũ hơn<ChevronRight size={14}/></button>
      </div>}
      {selected && <ManagementDialog title="Ảnh test từ ESP32" onClose={() => { setSelected(null); setError(''); }}>
        <div className="space-y-3 text-sm">
          <p>{selected.mssv || 'Thẻ chưa đăng ký'} · {timestamp(selected)}</p>
          <TestImage id={selected.id} large/>
          <p>Độ nét {selected.sharpness} · Độ sáng {selected.brightness}/255</p>
          {error && <p role="alert" className="error">{error}</p>}
          <button className="btn text-rose-700" disabled={busy} onClick={() => change('delete')}><Trash2 size={15}/>Xóa ảnh</button>
        </div>
      </ManagementDialog>}
    </section>
  );
}
