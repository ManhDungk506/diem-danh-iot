import { attendanceService } from '../services/attendanceService';
import StudentPhoto from './StudentPhoto';

export default function AttendancePhoto({ recordId, name, mssv, time }) {
  if (!recordId) {
    return <span className="text-xs text-slate-500">{time ? 'Chưa có ảnh' : '—'}</span>;
  }
  return <StudentPhoto key={recordId} photoId={recordId} getPhoto={attendanceService.getPhoto}
    title="Ảnh điểm danh" name={name} mssv={mssv} time={time} compact/>;
}
