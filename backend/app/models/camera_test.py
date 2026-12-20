from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.orm import deferred, relationship

from app.db.base import Base


class CameraTest(Base):
    __tablename__ = "camera_tests"

    reader = Column(String(64), primary_key=True)
    test_id = Column(String(32), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    last_ping = Column(DateTime, nullable=True)


class CameraTestPhoto(Base):
    __tablename__ = "camera_test_photos"
    __table_args__ = {"sqlite_autoincrement": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=True, index=True)
    captured_at = Column(DateTime, nullable=False)
    sharpness = Column(Float, nullable=False)
    brightness = Column(Float, nullable=False)
    photo = deferred(Column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql"), nullable=False))
    student = relationship("Student", back_populates="test_photos")
