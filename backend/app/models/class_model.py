from sqlalchemy import Column, Integer, String, DateTime, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class ClassModel(Base):
    __tablename__ = "classes"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    class_code = Column(String(30), unique=True, index=True, nullable=False)
    class_name = Column(String(100), nullable=False)
    academic_year = Column(String(20), nullable=False)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    
    # Quan hệ
    students = relationship("Student", back_populates="student_class")
    courses = relationship("Course", back_populates="class_obj")
    sessions = relationship("AttendanceSession", back_populates="class_obj")
