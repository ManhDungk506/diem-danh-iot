from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import relationship
from app.db.base import Base


class RfidCard(Base):
    __tablename__ = "rfid_cards"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    card_uid = Column(String(32), unique=True, index=True, nullable=False)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False)
    status = Column(String(20), default="active", index=True, nullable=False)  # active, locked, revoked, lost
    issued_at = Column(DateTime, server_default=func.now(), nullable=False)
    issued_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    locked_reason = Column(Text, nullable=True)
    revoked_reason = Column(Text, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    last_used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    student = relationship("Student", back_populates="rfid_cards")
    issuer = relationship("User", foreign_keys=[issued_by])
    history = relationship("RfidCardHistory", back_populates="card")
