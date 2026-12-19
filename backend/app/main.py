import os
import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.config import settings
from app.core.exceptions import AttendanceException
from app.db.init_db import init_db
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder
from app.services.debug_capture_service import DebugCaptureService
from app.api.v1 import auth, students, classes, subjects, courses, sessions, attendance, devices, reports, rfid, administration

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
        
    maintenance = asyncio.create_task(prune_debug_periodically())
    try:
        yield
    finally:
        maintenance.cancel()
        with suppress(asyncio.CancelledError):
            await maintenance
        ai_models.clear()


async def prune_debug_periodically():
    while True:
        await asyncio.sleep(3600)
        try:
            await asyncio.to_thread(DebugCaptureService().prune_expired_captures)
        except OSError as exc:
            logger.warning("Không thể dọn ảnh debug hết hạn (%s)", type(exc).__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Hệ thống điểm danh và quản lý sinh viên bằng thẻ RFID kết hợp AI xác minh khuôn mặt và IoT",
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

# Đăng ký Global Exception Handlers chuẩn hóa mã lỗi
@app.exception_handler(AttendanceException)
async def attendance_exception_handler(request: Request, exc: AttendanceException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "error_code": "VALIDATION_ERROR",
                "message": "Dữ liệu đầu vào không hợp lệ.",
                "details": [
                    {"field": list(error["loc"]), "code": error["type"]}
                    for error in exc.errors()
                ],
            }
        },
    )


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    logger.warning("Xung đột dữ liệu tại %s (%s)", request.url.path, type(exc.orig).__name__)
    return JSONResponse(
        status_code=409,
        content={
            "detail": {
                "error_code": "DATA_CONFLICT",
                "message": "Xung đột dữ liệu hoặc bản ghi đã tồn tại.",
                "details": {},
            }
        },
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.error("Lỗi cơ sở dữ liệu tại %s (%s)", request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={
            "detail": {
                "error_code": "DATABASE_ERROR",
                "message": "Lỗi cơ sở dữ liệu khi xử lý yêu cầu.",
                "details": {},
            }
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error("Lỗi xử lý tại %s (%s)", request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={
            "detail": {
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "Lỗi máy chủ nội bộ. Vui lòng thử lại sau.",
                "details": {},
            }
        },
    )


# Đăng ký các router API v1
api_prefix = settings.API_V1_STR
app.include_router(auth.router, prefix=api_prefix)
app.include_router(students.router, prefix=api_prefix)
app.include_router(classes.router, prefix=api_prefix)
app.include_router(subjects.router, prefix=api_prefix)
app.include_router(courses.router, prefix=api_prefix)
app.include_router(sessions.router, prefix=api_prefix)
app.include_router(attendance.router, prefix=api_prefix)
app.include_router(devices.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(rfid.router, prefix=api_prefix)
app.include_router(administration.router, prefix=api_prefix)

@app.get("/")
def root():
    return {
        "system": settings.PROJECT_NAME,
        "status": "online",
        "docs_url": "/docs",
        "version": "1.0.0"
    }
