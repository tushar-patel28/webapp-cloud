from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, DateTime, ForeignKey, Index
from .base import Base

class Image(Base):
    """Image model for product images stored in S3."""
    __tablename__ = "images"

    # Primary key
    image_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )
    
    # Foreign key to product
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # Image information
    file_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    date_created: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    
    s3_bucket_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )
    
    # S3 metadata
    etag: Mapped[str] = mapped_column(
        String(255),
        nullable=True
    )
    
    last_modified: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    # Relationship to product
    product: Mapped["Product"] = relationship(
        "Product",
        back_populates="images"
    )

    __table_args__ = (
        Index("idx_image_product", "product_id"),
        Index("idx_image_date_created", "date_created"),
    )