from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class Course(Base):
    """Bảng Lớp học phần (Course Section) kết hợp Môn học + Lớp + Giảng viên."""
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    course_code = Column(String(40), unique=True, index=True, nullable=False)
    course_name = Column(String(150), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    lecturer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    semester = Column(String(30), default="HK1 2026-2027", nullable=False)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    # Quan hệ
    subject = relationship("Subject", back_populates="courses")
    class_obj = relationship("ClassModel", back_populates="courses")
    lecturer = relationship("User")
    enrollments = relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    sessions = relationship("AttendanceSession", back_populates="course")
