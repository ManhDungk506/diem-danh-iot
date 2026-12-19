from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import relationship
from app.db.base import Base


class RfidCardHistory(Base):
    __tablename__ = "rfid_card_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    card_id = Column(Integer, ForeignKey("rfid_cards.id", ondelete="SET NULL"), nullable=True)
    card_uid = Column(String(32), index=True, nullable=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"), index=True, nullable=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    job_id = Column(Integer, ForeignKey("card_issuance_jobs.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(30), index=True, nullable=False)  # issued, reissued, locked, unlocked, revoked, marked_lost, rejected_tap, write_failed
    performed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    card = relationship("RfidCard", back_populates="history")
    student = relationship("Student")
    device = relationship("Device")
    performer = relationship("User", foreign_keys=[performed_by])
