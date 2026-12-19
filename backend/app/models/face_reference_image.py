from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base


class FaceReferenceImage(Base):
    """Lưu danh sách ảnh khuôn mặt tham chiếu (nhiều góc chụp) cho từng sinh viên."""
    __tablename__ = "face_reference_images"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    image_reference = Column(String(255), nullable=False)
    embedding = Column(Text, nullable=False)
    sharpness = Column(Float, nullable=True)
    brightness = Column(Float, nullable=True)
    det_confidence = Column(Float, nullable=True)
    source_type = Column(String(30), default="upload", nullable=False)  # 'upload', 'webcam'
    registered_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    student = relationship("Student", back_populates="face_reference_images")
