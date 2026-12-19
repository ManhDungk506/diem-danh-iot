import logging
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from pathlib import Path
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import BACKEND_DIR, settings
from app.db.base import Base

logger = logging.getLogger(__name__)

# Cấu hình cơ sở dữ liệu chính thức: SQLite (không yêu cầu cài đặt MySQL hay Docker)
db_url = make_url(settings.DATABASE_URL)
connect_args = {}

if db_url.get_backend_name() == "sqlite":
    connect_args["check_same_thread"] = False
    if db_url.database and db_url.database != ":memory:" and not db_url.query.get("uri"):
        db_url = db_url.set(database=str((BACKEND_DIR / Path(db_url.database)).resolve()))


engine = create_engine(db_url, connect_args=connect_args, pool_pre_ping=True)


def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """Bật kiểm tra ràng buộc khóa ngoại (PRAGMA foreign_keys = ON) cho mọi kết nối SQLite."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


if db_url.get_backend_name() == "sqlite":
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)

with engine.connect():
    logger.info("Kết nối cơ sở dữ liệu thành công.")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Dependency cung cấp DB session cho từng request và bảo đảm giải phóng."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
