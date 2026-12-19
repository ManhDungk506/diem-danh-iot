from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func

from app.db.base import Base


class SessionRosterMember(Base):
    __tablename__ = "session_roster_members"

    session_id = Column(Integer, ForeignKey("attendance_sessions.id", ondelete="CASCADE"), primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id"), primary_key=True)


class SystemAuditLog(Base):
    __tablename__ = "system_audit_logs"

    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(50), nullable=False, index=True)
    target_id = Column(Integer, nullable=True)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
