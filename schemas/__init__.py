# Import all schemas for easy access
from .user import (
    UserCreateRequest,
    UserUpdateRequest, 
    UserResponse,
    UserCreateResponse,
    ErrorResponse
)
from .product import (
    ProductCreateRequest,
    ProductUpdateRequest,
    ProductResponse,
    ProductCreateResponse
)

__all__ = [
    "UserCreateRequest",
    "UserUpdateRequest",
    "UserResponse", 
    "UserCreateResponse",
    "ErrorResponse",
    "ProductCreateRequest",
    "ProductUpdateRequest", 
    "ProductResponse",
    "ProductCreateResponse"
]