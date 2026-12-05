from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class FaceProfile(Base):
    __tablename__ = "face_profiles"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False)
    image_reference = Column(String(255), nullable=False)
    embedding = Column(Text, nullable=False) # JSON list của 128 phần tử float
    model_name = Column(String(50), default="SFace", nullable=False)
    model_version = Column(String(30), default="2021dec", nullable=False)
    registration_status = Column(String(20), default="active", nullable=False) # 'active', 'pending', 'inactive'
    registered_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Quan hệ
    student = relationship("Student", back_populates="face_profile")
    registrant = relationship("User")
