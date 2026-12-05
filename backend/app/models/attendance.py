from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    attendance_time = Column(DateTime, server_default=func.now(), nullable=False)
    status = Column(String(20), default="present", nullable=False) # 'present', 'late', 'excused'
    verification_method = Column(String(50), default="QR_AND_FACE_AI", nullable=False)
    verification_score = Column(Float, nullable=True) # Cosine similarity score
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    
    # RÀNG BUỘC CỐT LÕI: 1 sinh viên chỉ có 1 bản ghi duy nhất trong 1 buổi học
    __table_args__ = (
        UniqueConstraint('session_id', 'student_id', name='uq_session_student'),
    )
    
    # Quan hệ
    session = relationship("AttendanceSession", back_populates="attendance_records")
    student = relationship("Student", back_populates="attendance_records")
    device = relationship("Device")
