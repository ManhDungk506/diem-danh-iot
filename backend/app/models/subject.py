from sqlalchemy import Boolean, Column, Integer, String, Text, DateTime, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class Subject(Base):
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    subject_code = Column(String(30), unique=True, index=True, nullable=False)
    subject_name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    is_archived = Column(Boolean, nullable=False, default=False, server_default="0")
    created_at = Column(DateTime, server_default=func.now())
    
    # Quan hệ
    sessions = relationship("AttendanceSession", back_populates="subject")
