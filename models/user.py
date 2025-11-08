from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, DateTime, Integer, Boolean, Index
from .base import Base

class User(Base):
    """User model for authentication and account management."""
    __tablename__ = "users"

    # Primary key
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )
    
    # User credentials and info
    username: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )
    
    password: Mapped[str] = mapped_column(
        String(255),  # BCrypt hashed password
        nullable=False
    )
    
    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    
    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    
    # Audit fields - read-only, set by application
    account_created: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    
    account_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Email verification fields
    email_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default='false'
    )
    
    verification_token: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        index=True
    )
    
    token_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    # Relationship to products - using string reference for forward declaration
    products: Mapped[list["Product"]] = relationship(
        "Product",
        back_populates="owner",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_user_username", "username"),
        Index("idx_user_created", "account_created"),
        Index("idx_user_verification_token", "verification_token"),
    )