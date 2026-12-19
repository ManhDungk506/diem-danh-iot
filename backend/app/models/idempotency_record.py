from sqlalchemy import Column, Integer, String, DateTime, Text, UniqueConstraint, func
from app.db.base import Base


class ApiIdempotencyRecord(Base):
    __tablename__ = "api_idempotency_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    request_id = Column(String(80), index=True, nullable=False)
    endpoint = Column(String(100), nullable=False)
    device_code = Column(String(50), nullable=True)
    http_status = Column(Integer, default=200, nullable=False)
    request_fingerprint = Column(Text, nullable=True)
    response_json = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    expires_at = Column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("request_id", "endpoint", name="uq_idempotency_request_endpoint"),
    )
