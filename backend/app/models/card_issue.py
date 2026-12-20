from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.db.base import Base


class CardIssue(Base):
    """One current request per physical reader, shared by all API workers."""
    __tablename__ = "card_issues"

    reader = Column(String(50), primary_key=True)
    request_id = Column(String(32), unique=True, nullable=False)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    mssv = Column(String(30), nullable=False)
    status = Column(String(16), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    card_uid = Column(String(20))
    message = Column(String(255))
