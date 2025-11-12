import base64
import re
import os
from typing import Optional, Tuple
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import SessionLocal
from models import User
from auth.password_utils import verify_password
from core.exceptions import handle_database_error

# HTTP Basic security scheme
security = HTTPBasic()

class BasicAuthError(HTTPException):
    """Custom exception for authentication errors."""
    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Basic"},
        )

def validate_email(email: str) -> bool:
    """
    Validate email format using regex.
    
    Args:
        email: Email address to validate
        
    Returns:
        bool: True if valid email format, False otherwise
    """
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(email_pattern, email) is not None

async def get_user_by_username(username: str, session: AsyncSession) -> Optional[User]:
    """
    Get user by username from database.
    """
    try:
        result = await session.execute(
            select(User).where(User.username == username.lower().strip())
        )
        return result.scalar_one_or_none()
    except Exception as e:
        handle_database_error(e)  # Will raise 503 if DB connection error
        return None

async def authenticate_user(username: str, password: str) -> Optional[User]:
    """
    Authenticate user with username and password.
    """
    if not validate_email(username):
        return None
    
    try:
        async with SessionLocal() as session:
            user = await get_user_by_username(username, session)
            if user and verify_password(password, user.password):
                return user
            return None
    except Exception as e:
        handle_database_error(e)  # Will raise 503 if DB connection error
        return None

async def get_current_user(credentials: HTTPBasicCredentials = Depends(security)) -> User:
    """
    FastAPI dependency to get current authenticated user.
    """
    try:
        user = await authenticate_user(credentials.username, credentials.password)
        if user is None:
            raise BasicAuthError("Invalid email or password")
        
        # Check email verification status (skip in test environments)
        SKIP_EMAIL_VERIFICATION = os.getenv('SKIP_EMAIL_VERIFICATION', 'false').lower() == 'true'
        
        if not user.email_verified and not SKIP_EMAIL_VERIFICATION:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Please verify your email address before accessing this resource"
            )
        
        return user
    except HTTPException:
        # Re-raise HTTP exceptions (like 503 from database errors or 403 from email verification)
        raise
    except Exception as e:
        handle_database_error(e)  # Will raise 503 if DB connection error
        raise BasicAuthError("Invalid email or password")

async def get_current_user_optional(credentials: Optional[HTTPBasicCredentials] = Depends(security)) -> Optional[User]:
    """Optional authentication - returns None if no credentials provided."""
    if credentials is None:
        return None
    return await get_current_user(credentials)

def parse_basic_auth_header(authorization: str) -> Optional[Tuple[str, str]]:
    """Parse Basic Authentication header manually."""
    try:
        if not authorization.startswith('Basic '):
            return None
        encoded_credentials = authorization[6:]
        decoded_bytes = base64.b64decode(encoded_credentials)
        decoded_str = decoded_bytes.decode('utf-8')
        if ':' not in decoded_str:
            return None
        username, password = decoded_str.split(':', 1)
        return username.strip(), password
    except Exception:
        return None

async def authenticate_from_header(authorization_header: str) -> Optional[User]:
    """Authenticate user from Authorization header string."""
    credentials = parse_basic_auth_header(authorization_header)
    if credentials is None:
        return None
    username, password = credentials
    return await authenticate_user(username, password)