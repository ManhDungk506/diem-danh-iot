from sqlalchemy import Column, Integer, String, Text, DateTime, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class Subject(Base):
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    subject_code = Column(String(30), unique=True, index=True, nullable=False)
    subject_name = Column(String(150), nullable=False)
    credits = Column(Integer, nullable=True)
    status = Column(String(20), default="active", nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    
    # Quan hệ
    courses = relationship("Course", back_populates="subject")
    sessions = relationship("AttendanceSession", back_populates="subject")
