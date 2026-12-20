import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.db.init_db import init_db
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder
from app.api.v1 import auth, students, classes, subjects, schedules, sessions, attendance, devices, reports, card_issues
from app.api.v1 import camera_tests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

# Bộ nạp sẵn mô hình AI vào RAM máy chủ một lần duy nhất
ai_models = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing system...")
    # 1. Khởi tạo cơ sở dữ liệu
    init_db()
    
    # 2. Tạo thư mục lưu ảnh an toàn
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    # 3. Nạp sẵn mô hình AI (FaceDetector & FaceEmbedder) vào bộ nhớ RAM
    logger.info("Pre-loading AI models (YuNet & SFace) into memory...")
    try:
        detector = FaceDetector()
        embedder = FaceEmbedder()
        ai_models["detector"] = detector
        ai_models["embedder"] = embedder
        logger.info("AI models pre-loaded successfully! Ready for fast verification.")
    except Exception as e:
        logger.error(f"Failed to pre-load AI models: {e}")
        
    yield
    
    logger.info("Shutting down system...")
    ai_models.clear()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Hệ thống điểm danh và quản lý sinh viên bằng quét QR Code kết hợp AI xác minh khuôn mặt và IoT",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Cấu hình CORS cho kết nối React Frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Cho phép Vite dev server (http://localhost:5173, etc.)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Phục vụ thư mục ảnh tham chiếu có kiểm soát
app.mount("/data/faces", StaticFiles(directory=settings.UPLOAD_DIR), name="faces")

# Đăng ký các router API v1
api_prefix = settings.API_V1_STR
app.include_router(auth.router, prefix=api_prefix)
app.include_router(students.router, prefix=api_prefix)
app.include_router(card_issues.router, prefix=api_prefix)
app.include_router(camera_tests.router, prefix=api_prefix)
app.include_router(classes.router, prefix=api_prefix)
app.include_router(subjects.router, prefix=api_prefix)
app.include_router(schedules.router, prefix=api_prefix)
app.include_router(sessions.router, prefix=api_prefix)
app.include_router(attendance.router, prefix=api_prefix)
app.include_router(devices.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)

@app.get("/")
def root():
    return {
        "system": settings.PROJECT_NAME,
        "status": "online",
        "docs_url": "/docs",
        "version": "1.0.0"
    }
