import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { 
  User, 
  Camera, 
  Upload, 
  CheckCircle2, 
  AlertCircle, 
  ArrowLeft, 
  RefreshCw
} from 'lucide-react';
import { authService } from '../services/authService';
import { studentService } from '../services/studentService';
import { useWebcam } from '../hooks/useWebcam';
import StudentPhoto from '../components/StudentPhoto';

export default function StudentDetailPage() {
  const { id } = useParams();
  return <StudentDetail key={id} id={id}/>;
}

function StudentDetail({ id }) {
  const role = authService.getCurrentUser()?.role;
  const [revision, setRevision] = useState(0);
  const [student, setStudent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Chế độ đăng ký ảnh: 'none' | 'upload' | 'webcam'
  const [registerMode, setRegisterMode] = useState('none');
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [actionMessage, setActionMessage] = useState(null);

  // Webcam hook
  const { videoRef, error: cameraError, isActive, startCamera, stopCamera, captureFrame } = useWebcam();
  const [webcamSnapshot, setWebcamSnapshot] = useState(null);

  useEffect(() => {
    let current = true;
    studentService.getStudent(id).then(({ data }) => {
      if (!current) return;
      setStudent(data);
      setError(null);
    }).catch(() => {
      if (current) setError('Không thể tải thông tin sinh viên.');
    }).finally(() => {
      if (current) setLoading(false);
    });
    return () => { current = false; };
  }, [id, revision]);

  useEffect(() => {
    if (previewUrl) return () => URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  // Xử lý chọn file ảnh từ máy
  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      setActionMessage(null);
    }
  };

  // Upload file ảnh
  const handleUploadFile = async () => {
    if (!selectedFile) return;
    setIsSubmitting(true);
    setActionMessage(null);
    try {
      await studentService.registerFaceUpload(student.id, selectedFile);
      setActionMessage({ type: 'success', text: 'Đăng ký ảnh khuôn mặt tham chiếu AI thành công!' });
      setSelectedFile(null);
      setPreviewUrl(null);
      setRegisterMode('none');
      setRevision(n => n + 1);
    } catch (err) {
      setActionMessage({
        type: 'error',
        text: err.response?.data?.detail?.message || err.response?.data?.detail || 'Lỗi đăng ký ảnh.'
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  // Chụp ảnh từ webcam
  const handleSnapFromWebcam = () => {
    const frameBase64 = captureFrame();
    if (frameBase64) {
      setWebcamSnapshot(frameBase64);
      setActionMessage(null);
    }
  };

  // Đăng ký ảnh chụp từ webcam
  const handleUploadWebcamSnapshot = async () => {
    if (!webcamSnapshot) return;
    setIsSubmitting(true);
    setActionMessage(null);
    try {
      await studentService.registerFaceBase64(student.id, webcamSnapshot);
      setActionMessage({ type: 'success', text: 'Trích xuất vector SFace và đăng ký khuôn mặt thành công!' });
      setWebcamSnapshot(null);
      stopCamera();
      setRegisterMode('none');
      setRevision(n => n + 1);
    } catch (err) {
      setActionMessage({
        type: 'error',
        text: err.response?.data?.detail?.message || err.response?.data?.detail || 'Lỗi xử lý ảnh.'
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 text-center text-slate-500 flex items-center justify-center gap-2">
        <RefreshCw className="w-5 h-5 animate-spin" /> Đang tải thông tin chi tiết sinh viên...
      </div>
    );
  }

  if (error || !student) {
    return (
      <div className="p-8 text-center text-rose-600 bg-rose-50 rounded-2xl border border-rose-200">
        <AlertCircle className="w-8 h-8 mx-auto mb-2" />
        <p className="font-semibold">{error || 'Không tìm thấy sinh viên.'}</p>
        <Link to="/students" className="mt-4 inline-block text-xs font-bold text-blue-600 hover:underline">
          &larr; Quay lại danh sách sinh viên
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Header & Back */}
      <div className="flex items-center justify-between">
        <Link
          to={student.class_id ? `/students?class=${student.class_id}` : "/students"}
          className="text-xs font-semibold text-slate-500 hover:text-slate-800 flex items-center gap-1.5"
        >
          <ArrowLeft className="w-4 h-4" /> Danh sách sinh viên
        </Link>
      </div>

      {actionMessage && (
        <div className={`p-4 rounded-2xl border flex items-center gap-3 text-xs font-medium ${
          actionMessage.type === 'success' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-rose-50 text-rose-800 border-rose-200'
        }`}>
          {actionMessage.type === 'success' ? <CheckCircle2 className="w-5 h-5 shrink-0 text-emerald-600" /> : <AlertCircle className="w-5 h-5 shrink-0 text-rose-600" />}
          <span>{actionMessage.text}</span>
        </div>
      )}

      {/* Thông tin sinh viên & Trạng thái khuôn mặt */}
      <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-2 space-y-4">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-lg">
              <User className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-slate-900">{student.full_name}</h2>
              <p className="text-xs text-slate-500 font-mono">MSSV: {student.mssv} · UID: {student.card_uid || 'Chưa gán'}</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs pt-2">
            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
              <span className="text-slate-400 block text-[11px]">Email</span>
              <span className="font-semibold text-slate-700">{student.email}</span>
            </div>
            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
              <span className="text-slate-400 block text-[11px]">Lớp Sinh Hoạt</span>
              <span className="font-semibold text-slate-700">{student.class_code || 'Chưa phân lớp'}</span>
            </div>
            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
              <span className="text-slate-400 block text-[11px]">Trạng Thái Hồ Sơ</span>
              <span className="font-semibold text-slate-700 capitalize">{student.status}</span>
            </div>
            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
              <span className="text-slate-400 block text-[11px]">Mô Hình AI Xác Minh</span>
              <span className="font-semibold text-blue-600">SFace (128-dim Vector)</span>
            </div>
          </div>
        </div>

        {/* Cột hiển thị trạng thái hồ sơ khuôn mặt */}
        <div className="flex flex-col items-center justify-center p-5 bg-slate-50 rounded-2xl border border-slate-100 text-center">
          {student.has_face_registered && (role === 'admin' || role === 'lecturer') ? (
            <div className="mb-3">
              <StudentPhoto key={revision} photoId={student.id} getPhoto={studentService.getFacePhoto}
                title="Ảnh đăng ký khuôn mặt" name={student.full_name} mssv={student.mssv}/>
            </div>
          ) : (
            <div className="w-14 h-14 rounded-2xl flex items-center justify-center mb-3 bg-amber-100 text-amber-600">
              <Camera className="w-7 h-7" />
            </div>
          )}
          <h4 className="font-bold text-xs text-slate-800">
            {student.has_face_registered ? 'Đã Có Hồ Sơ Khuôn Mặt' : 'Chưa Có Hồ Sơ Khuôn Mặt'}
          </h4>
          <p className="text-[11px] text-slate-500 mt-1 mb-4">
            {student.has_face_registered ? 'Vector đặc trưng tham chiếu đã sẵn sàng để đối chiếu khi quét thẻ.' : 'Cần đăng ký ảnh mẫu để AI nhận diện khi điểm danh.'}
          </p>

          {role === 'admin' && <div className="flex flex-col gap-2 w-full">
            <button
              onClick={() => {
                setRegisterMode('webcam');
                startCamera();
              }}
              className="w-full py-2 px-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center justify-center gap-1.5 shadow-md shadow-blue-600/20"
            >
              <Camera className="w-3.5 h-3.5" /> Chụp Qua Webcam
            </button>
            <button
              onClick={() => {
                setRegisterMode('upload');
                stopCamera();
              }}
              className="w-full py-2 px-3 rounded-xl bg-white hover:bg-slate-100 border border-slate-200 text-slate-700 font-medium text-xs flex items-center justify-center gap-1.5"
            >
              <Upload className="w-3.5 h-3.5" /> Tải Lên Từ Máy Tính
            </button>
          </div>}
        </div>
      </div>

      {/* KHU VỰC ĐĂNG KÝ ẢNH KHUÔN MẶT */}
      {registerMode === 'upload' && (
        <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h3 className="font-bold text-sm text-slate-800 flex items-center gap-2">
              <Upload className="w-4 h-4 text-blue-600" /> Tải Ảnh Khuôn Mặt Tham Chiếu
            </h3>
            <button
              onClick={() => setRegisterMode('none')}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              Đóng
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-center">
            <div className="border-2 border-dashed border-slate-300 rounded-2xl p-6 text-center hover:border-blue-400 transition-colors">
              <Upload className="w-8 h-8 text-slate-400 mx-auto mb-2" />
              <p className="text-xs font-semibold text-slate-700">Chọn ảnh chân dung rõ mặt</p>
              <p className="text-[11px] text-slate-400 mt-1">Định dạng JPG, PNG (rõ nét, không đeo khẩu trang/kính đen)</p>
              <input
                type="file"
                accept="image/jpeg,image/png"
                onChange={handleFileChange}
                className="mt-3 text-xs text-slate-500 file:mr-2 file:py-1 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
              />
            </div>

            {previewUrl && (
              <div className="flex flex-col items-center p-4 bg-slate-50 rounded-2xl border border-slate-100">
                <img src={previewUrl} alt="Xem trước" className="w-36 h-36 object-cover rounded-xl shadow-md mb-3" />
                <button
                  onClick={handleUploadFile}
                  disabled={isSubmitting}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center gap-1.5 shadow-md shadow-blue-600/20 disabled:opacity-50"
                >
                  {isSubmitting ? 'AI đang phân tích...' : 'Lưu Hồ Sơ Khuôn Mặt'}
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {registerMode === 'webcam' && (
        <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h3 className="font-bold text-sm text-slate-800 flex items-center gap-2">
              <Camera className="w-4 h-4 text-blue-600" /> Chụp Khuôn Mặt Trực Tiếp Bằng Webcam
            </h3>
            <button
              onClick={() => {
                stopCamera();
                setRegisterMode('none');
              }}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              Đóng
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-center">
            <div className="relative aspect-4/3 bg-slate-900 rounded-2xl overflow-hidden border border-slate-700">
              <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
              <div className="absolute inset-0 border-2 border-dashed border-blue-400/80 rounded-full m-8 pointer-events-none" />
              <button
                disabled={!isActive}
                onClick={handleSnapFromWebcam}
                className="absolute bottom-3 left-1/2 -translate-x-1/2 px-4 py-1.5 rounded-full bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs shadow-lg shadow-blue-600/40 flex items-center gap-1.5"
              >
                <Camera className="w-3.5 h-3.5" /> Chụp Ngay
              </button>
            </div>

            {cameraError && <p className="error">{cameraError}</p>}
            {webcamSnapshot && (
              <div className="flex flex-col items-center p-4 bg-slate-50 rounded-2xl border border-slate-100">
                <span className="text-xs font-semibold text-slate-600 mb-2">Ảnh Chụp Từ Webcam:</span>
                <img src={webcamSnapshot} alt="Snapshot" className="w-44 h-44 object-cover rounded-xl shadow-md mb-4" />
                <div className="flex gap-2">
                  <button
                    onClick={() => setWebcamSnapshot(null)}
                    className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-100"
                  >
                    Chụp Lại
                  </button>
                  <button
                    onClick={handleUploadWebcamSnapshot}
                    disabled={isSubmitting}
                    className="px-4 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium shadow-md shadow-blue-600/20 disabled:opacity-50"
                  >
                    {isSubmitting ? 'AI đang trích xuất...' : 'Xác Nhận & Lưu Vector'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
