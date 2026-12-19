from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import relationship
from app.db.base import Base


class CardIssuanceJob(Base):
    __tablename__ = "card_issuance_jobs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    job_code = Column(String(64), unique=True, index=True, nullable=False)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False)
    requested_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action_type = Column(String(20), default="issue_new", nullable=False)  # issue_new, reissue
    target_mssv = Column(String(32), nullable=False)
    card_uid = Column(String(32), nullable=True)
    status = Column(String(20), default="pending", index=True, nullable=False)  # pending, in_progress, completed, failed, cancelled, expired
    failure_code = Column(String(50), nullable=True)
    failure_reason = Column(Text, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    student = relationship("Student")
    device = relationship("Device")
    requester = relationship("User", foreign_keys=[requested_by])
