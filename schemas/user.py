from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, validator
import re

class UserCreateRequest(BaseModel):
    """Request model for creating a new user account."""
    
    username: EmailStr = Field(..., description="User's email address (username)")
    password: str = Field(..., min_length=1, description="User's password")
    first_name: str = Field(..., min_length=1, max_length=100, description="User's first name")
    last_name: str = Field(..., min_length=1, max_length=100, description="User's last name")

    @validator('username')
    def username_must_be_lowercase(cls, v):
        """Ensure username is lowercase and stripped."""
        return v.lower().strip()

    @validator('first_name', 'last_name')
    def names_must_be_valid(cls, v):
        """Validate name fields."""
        v = v.strip()
        if not v:
            raise ValueError('Name cannot be empty or just whitespace')
        return v

    @validator('password')
    def password_must_be_strong(cls, v):
        """Basic password validation."""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "first_name": "Jane",
                "last_name": "Doe",
                "password": "somepassword",
                "username": "jane.doe@example.com"
            }
        }

class UserUpdateRequest(BaseModel):
    """Request model for updating user information."""
    
    first_name: Optional[str] = Field(None, min_length=1, max_length=100, description="Updated first name")
    last_name: Optional[str] = Field(None, min_length=1, max_length=100, description="Updated last name")  
    password: Optional[str] = Field(None, min_length=1, description="Updated password")
    username: Optional[EmailStr] = Field(None, description="Updated username (email)")

    @validator('username')
    def username_must_be_lowercase(cls, v):
        """Ensure username is lowercase and stripped."""
        if v is not None:
            return v.lower().strip()
        return v

    @validator('first_name', 'last_name')
    def names_must_be_valid(cls, v):
        """Validate name fields if provided."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError('Name cannot be empty or just whitespace')
        return v

    @validator('password')
    def password_must_be_strong(cls, v):
        """Validate password if provided."""
        if v is not None:
            if len(v) < 8:
                raise ValueError('Password must be at least 8 characters long')
            if not re.search(r'[A-Z]', v):
                raise ValueError('Password must contain at least one uppercase letter')
            if not re.search(r'[a-z]', v):
                raise ValueError('Password must contain at least one lowercase letter')
            if not re.search(r'\d', v):
                raise ValueError('Password must contain at least one digit')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "first_name": "Jane",
                "last_name": "Doe",
                "password": "somepassword",
                "username": "jane.doe@example.com"
            }
        }

class UserResponse(BaseModel):
    """Response model for user information (excludes password)."""
    
    id: int = Field(..., description="User's unique identifier")
    first_name: str = Field(..., description="User's first name")
    last_name: str = Field(..., description="User's last name")
    username: str = Field(..., description="User's email address (username)")
    account_created: datetime = Field(..., description="Account creation timestamp")
    account_updated: datetime = Field(..., description="Account last updated timestamp")

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "first_name": "Jane",
                "last_name": "Doe",
                "username": "jane.doe@example.com",
                "account_created": "2016-08-29T09:12:33.001Z",
                "account_updated": "2016-08-29T09:12:33.001Z"
            }
        }

class UserCreateResponse(UserResponse):
    """Response model specifically for user creation - 201 Created."""
    pass

# Error response models
class ErrorResponse(BaseModel):
    """Standard error response model."""
    detail: str = Field(..., description="Error message")
    
    class Config:
        json_schema_extra = {
            "example": {
                "detail": "User with this email already exists"
            }
        }