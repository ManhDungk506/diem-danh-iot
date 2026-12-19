from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class Student(Base):
    __tablename__ = "students"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    mssv = Column(String(30), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="active", nullable=False) # 'active', 'suspended', 'graduated'
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Quan hệ
    student_class = relationship("ClassModel", back_populates="students")
    face_profile = relationship("FaceProfile", back_populates="student", uselist=False, cascade="all, delete-orphan")
    face_reference_images = relationship(
        "FaceReferenceImage",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="FaceReferenceImage.id.asc()",
    )
    enrollments = relationship("Enrollment", back_populates="student", cascade="all, delete-orphan")
    rfid_cards = relationship("RfidCard", back_populates="student", cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="student", cascade="all, delete-orphan")
    verification_logs = relationship("VerificationLog", back_populates="student")
