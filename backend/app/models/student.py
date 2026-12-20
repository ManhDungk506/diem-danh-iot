from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class Student(Base):
    __tablename__ = "students"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    mssv = Column(String(30), unique=True, index=True, nullable=False)
    card_uid = Column(String(20), unique=True, nullable=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="active", nullable=False) # 'active', 'suspended', 'graduated'
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    @property
    def class_code(self):
        return self.student_class.class_code if self.student_class else None

    @property
    def has_face_registered(self):
        return bool(self.face_profile and self.face_profile.registration_status == "active")

    # Quan hệ
    student_class = relationship("ClassModel", back_populates="students")
    face_profile = relationship("FaceProfile", back_populates="student", uselist=False, cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="student", cascade="all, delete-orphan")
    test_photos = relationship("CameraTestPhoto", back_populates="student", cascade="all, delete-orphan")
    verification_logs = relationship("VerificationLog", back_populates="student")
