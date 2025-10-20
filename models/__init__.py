# Import all models to ensure they're registered with SQLAlchemy
from .base import Base
from .health_check import HealthCheck
from .user import User
from .product import Product
from .image import Image

# Make models available for import
__all__ = ["Base", "HealthCheck", "User", "Product", "Image"]