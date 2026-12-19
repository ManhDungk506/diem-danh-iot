from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class VerificationLog(Base):
    __tablename__ = "verification_logs"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("attendance_sessions.id", ondelete="SET NULL"), nullable=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"), nullable=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    request_id = Column(String(64), nullable=False, index=True)
    transaction_id = Column(String(64), nullable=True, index=True)
    attempt_number = Column(Integer, nullable=True)
    capture_id = Column(String(80), nullable=True)
    analysis_json = Column(Text, nullable=True)
    result_code = Column(String(30), nullable=False) # MATCH, NO_MATCH, UNCERTAIN, NO_FACE, MULTIPLE_FACES, LOW_QUALITY, ALREADY_ATTENDED, etc.
    verification_score = Column(Float, nullable=True)
    processing_time_ms = Column(Float, nullable=True)
    failure_reason = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    
    # Quan hệ
    session = relationship("AttendanceSession", back_populates="verification_logs")
    student = relationship("Student", back_populates="verification_logs")
    device = relationship("Device")
