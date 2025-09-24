from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import BigInteger, DateTime, Index
from .base import Base

class HealthCheck(Base):
    """One row is inserted per successful /healthz call."""
    __tablename__ = "health_checks"

    check_id: Mapped[int] = mapped_column(
        BigInteger, 
        primary_key=True, 
        autoincrement=True
    )
    check_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),    # TIMESTAMPTZ
        nullable=False,
        default=lambda: datetime.now(timezone.utc),  # store UTC timestamp
    )

    __table_args__ = (Index("idx_health_check_datetime", "check_datetime"),)