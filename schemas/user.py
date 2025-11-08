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
        """Validate name fields - only alphabetic characters allowed."""
        v = v.strip()
        if not v:
            raise ValueError('Name cannot be empty or just whitespace')
        
        # Check if name contains only alphabetic characters (and spaces/hyphens for compound names)
        if not all(c.isalpha() or c in [' ', '-', "'"] for c in v):
            raise ValueError('Name can only contain letters, spaces, hyphens, and apostrophes')
        
        # Ensure name doesn't start or end with space/hyphen
        if v.startswith((' ', '-')) or v.endswith((' ', '-')):
            raise ValueError('Name cannot start or end with spaces or hyphens')
        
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
    """Request model for updating user information - all fields required for PUT."""
    
    first_name: str = Field(..., min_length=1, max_length=100, description="Updated first name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Updated last name")  
    password: str = Field(..., min_length=1, description="Updated password")
    username: Optional[EmailStr] = Field(None, description="Updated username (email)")

    @validator('username')
    def username_must_be_lowercase(cls, v):
        """Ensure username is lowercase and stripped."""
        return v.lower().strip()

    @validator('first_name', 'last_name')
    def names_must_be_valid(cls, v):
        """Validate name fields - only alphabetic characters allowed."""
        v = v.strip()
        if not v:
            raise ValueError('Name cannot be empty or just whitespace')
        
        # Check if name contains only alphabetic characters (and spaces/hyphens for compound names)
        if not all(c.isalpha() or c in [' ', '-', "'"] for c in v):
            raise ValueError('Name can only contain letters, spaces, hyphens, and apostrophes')
        
        # Ensure name doesn't start or end with space/hyphen
        if v.startswith((' ', '-')) or v.endswith((' ', '-')):
            raise ValueError('Name cannot start or end with spaces or hyphens')
        
        return v

    @validator('password')
    def password_must_be_strong(cls, v):
        """Validate password."""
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
                "password": "somepassword"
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
    email_verified: bool = Field(..., description="Email verification status")

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "first_name": "Jane",
                "last_name": "Doe",
                "username": "jane.doe@example.com",
                "account_created": "2016-08-29T09:12:33.001Z",
                "account_updated": "2016-08-29T09:12:33.001Z",
                "email_verified": False
            }
        }

class UserCreateResponse(UserResponse):
    """Response model specifically for user creation - 201 Created."""
    pass

class EmailVerificationRequest(BaseModel):
    """Request model for email verification."""
    email: EmailStr
    token: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "jane.doe@example.com",
                "token": "550e8400-e29b-41d4-a716-446655440000"
            }
        }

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