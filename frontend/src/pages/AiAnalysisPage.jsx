import { useEffect, useState } from 'react';
import { authService } from '../services/authService';
import { deviceService } from '../services/deviceService';
import { attendanceService } from '../services/attendanceService';
import { extractErrorMessage } from '../utils/errorMapper';
import AiPipelineInspector from '../components/AiPipelineInspector';
import { buildInspectorDataFromLog } from '../utils/aiInspectorData';
import SettingsPage from './SettingsPage';

export default function AiAnalysisPage() {
  const [tab, setTab] = useState('history');
  const [logs, setLogs] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');
  const isAdmin = authService.getCurrentUser()?.role === 'admin';

  useEffect(() => {
    attendanceService.getLogs({ limit: 200 }).then(({ data }) => setLogs(data)).catch((err) => {
      setError(extractErrorMessage(err, 'Không tải được lịch sử xác minh.'));
    });
  }, []);

  async function deleteSelectedCapture() {
    if (!selected?.capture_id || !window.confirm('Xóa các ảnh tạm của lần chụp này?')) return;
    try {
      await deviceService.deleteDebugImage(selected.device_code, selected.capture_id);
      const { data } = await attendanceService.getLogs({ limit: 200 });
      setLogs(data);
      setSelected(data.find((item) => item.id === selected.id) || null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Không xóa được ảnh tạm.'));
    }
  }

  const attempts = selected?.transaction_id
    ? logs.filter((item) => item.transaction_id === selected.transaction_id && item.device_code === selected.device_code)
        .sort((a, b) => (a.attempt_number || 0) - (b.attempt_number || 0))
    : selected ? [selected] : [];

  return <section className="space-y-4">
    <h1 className="text-2xl font-bold">Phân tích AI</h1>
    <nav aria-label="Phân tích AI" className="flex flex-wrap gap-2">
      {[['history','Lịch sử xác minh'], ['detail','Chi tiết phân tích AI'], ...(isAdmin ? [['settings','Cấu hình AI']] : [])].map(([key,label]) =>
        <button key={key} type="button" aria-pressed={key === tab}
          className={key === tab ? 'rounded-lg bg-blue-600 px-4 py-2 text-white' : 'rounded-lg border bg-white px-4 py-2'}
          onClick={() => setTab(key)}>{label}</button>)}
    </nav>
    {error && <p role="alert" className="text-rose-700">{error}</p>}
    {tab === 'history' && <>
      {!logs && !error && <p>Đang tải lịch sử…</p>}
      {logs?.length === 0 && <p>Chưa có lượt xác minh trong phạm vi được giao.</p>}
      {!!logs?.length && <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="w-full min-w-[780px] text-left text-sm">
          <thead><tr>{['Sinh viên', 'Phiên và thiết bị', 'Thời gian', 'Giao dịch', 'Lần chụp', 'Kết quả', 'SFace'].map((label) =>
            <th className="p-3" key={label}>{label}</th>)}</tr></thead>
          <tbody>{logs.map((item) => <tr key={item.id} className="border-t">
            <td className="p-3"><b>{item.student_name}</b><div>{item.mssv}</div></td>
            <td>{item.session_code || '—'}<div>{item.device_code || '—'}</div></td>
            <td>{new Date(item.created_at).toLocaleString('vi-VN')}</td>
            <td className="max-w-48 break-all">{item.transaction_id || '—'}</td>
            <td>{item.attempt_number ? `${item.attempt_number}/3` : '—'}</td>
            <td><button className="font-medium text-blue-700" onClick={() => { setSelected(item); setTab('detail'); }}>{item.result_code}</button></td>
            <td>{item.verification_score?.toFixed(4) ?? '—'}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    </>}
    {tab === 'detail' && (selected ? <>
      <div className="flex flex-wrap items-center gap-2">
        <b>{selected.student_name} · {selected.mssv}</b>
        {attempts.map((item) => <button className="rounded border bg-white px-2 py-1" key={item.id}
          aria-pressed={item.id === selected.id} onClick={() => setSelected(item)}>Lần {item.attempt_number || '—'}</button>)}
      </div>
      {isAdmin && selected.analysis?.original_image_url && <button onClick={deleteSelectedCapture} className="text-rose-700">Xóa ảnh tạm của lần chụp</button>}
      {selected.analysis ? <AiPipelineInspector data={buildInspectorDataFromLog(selected)} /> :
        <p>Lượt này dừng trước khi chạy phân tích ảnh hoặc không có dữ liệu phân tích.</p>}
    </> : <p>Chọn một lượt trong lịch sử xác minh để xem ảnh và các bước phân tích.</p>)}
    {tab === 'settings' && isAdmin && <SettingsPage />}
  </section>;
}
