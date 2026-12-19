from sqlalchemy import Boolean, Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_code = Column(String(50), unique=True, index=True, nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    lecturer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    late_after_minutes = Column(Integer, default=15, nullable=False)
    status = Column(String(20), default="pending", nullable=False) # 'pending', 'active', 'closed'
    roster_frozen = Column(Boolean, default=False, server_default="0", nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    
    # Quan hệ
    course = relationship("Course", back_populates="sessions")
    class_obj = relationship("ClassModel", back_populates="sessions")
    subject = relationship("Subject", back_populates="sessions")
    lecturer = relationship("User", back_populates="sessions")
    device = relationship("Device", foreign_keys=[device_id])
    attendance_records = relationship("AttendanceRecord", back_populates="session", cascade="all, delete-orphan")
    verification_logs = relationship("VerificationLog", back_populates="session")
