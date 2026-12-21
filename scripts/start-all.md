# HƯỚNG DẪN KHỞI CHẠY TOÀN BỘ HỆ THỐNG TRÊN WINDOWS

Với ESP32-S3 chạy qua Blynk V6, dùng [START-SYSTEM.bat và hướng dẫn cấu hình](../docs/tu-dong-hoa-diem-danh.md). Các cách bên dưới chỉ khởi chạy backend và frontend local.

Hệ thống bao gồm 2 thành phần chính: **Backend (FastAPI)** và **Frontend (React Vite)**.

---

## Cách 1: Khởi chạy nhanh bằng file kịch bản (.bat)
1. Nhấp đúp chuột vào file `scripts/start-backend.bat` để chạy Backend FastAPI (cổng 8000).
2. Nhấp đúp chuột vào file `scripts/start-frontend.bat` để chạy Frontend React (cổng 5173).
3. Mở trình duyệt web và truy cập: **`http://localhost:5173`**.

---

## Cách 2: Khởi chạy thủ công từ terminal VS Code

### 1. Khởi chạy Backend (Terminal 1)
```powershell
cd backend
.\venv\Scripts\activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
* Tài liệu Swagger API: `http://localhost:8000/docs`

### 2. Khởi chạy Frontend (Terminal 2)
```powershell
cd frontend
npm run dev
```
* Giao diện người dùng: `http://localhost:5173`

---

## 3. Chạy kiểm thử tự động (Unit Tests)
```powershell
cd backend
.\venv\Scripts\python -m pytest -v
```
Toàn bộ 16 ca kiểm thử về AI, QR, Database Transaction, Chống trùng và Giới hạn thử sẽ được thực thi tự động.
