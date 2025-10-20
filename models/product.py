from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, DateTime, ForeignKey, Index, CheckConstraint
from .base import Base
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .image import Image

class Product(Base):
    """Product model for inventory management."""
    __tablename__ = "products"

    # Primary key
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )
    
    # Product information
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    description: Mapped[str] = mapped_column(
        String(1000),
        nullable=False
    )
    
    sku: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True
    )
    
    manufacturer: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )
    
    # Audit fields
    date_added: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    
    date_last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Foreign key to user (owner)
    owner_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # Relationship to user
    owner: Mapped["User"] = relationship(
        "User",
        back_populates="products"
    )
    
    # Relationship to images
    images: Mapped[list["Image"]] = relationship(
        "Image",
        back_populates="product",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        # Quantity must be >= 0
        CheckConstraint("quantity >= 0", name="check_quantity_non_negative"),
        Index("idx_product_sku", "sku"),
        Index("idx_product_owner", "owner_user_id"),
        Index("idx_product_date_added", "date_added"),
    )