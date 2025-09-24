import base64
import re
from typing import Optional, Tuple
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import SessionLocal
from models import User
from auth.password_utils import verify_password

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
    
    Args:
        username: User's username (email)
        session: Database session
        
    Returns:
        User object if found, None otherwise
    """
    try:
        result = await session.execute(
            select(User).where(User.username == username.lower().strip())
        )
        return result.scalar_one_or_none()
    except Exception:
        return None

async def authenticate_user(username: str, password: str) -> Optional[User]:
    """
    Authenticate user with username and password.
    
    Args:
        username: User's username (email)
        password: User's plaintext password
        
    Returns:
        User object if authentication successful, None otherwise
    """
    # Validate email format first
    if not validate_email(username):
        return None
    
    async with SessionLocal() as session:
        user = await get_user_by_username(username, session)
        
        if user and verify_password(password, user.password):
            return user
        
        return None

async def get_current_user(credentials: HTTPBasicCredentials = Depends(security)) -> User:
    """
    FastAPI dependency to get current authenticated user.
    
    Args:
        credentials: HTTP Basic Auth credentials
        
    Returns:
        User object if authentication successful
        
    Raises:
        HTTPException: 401 if authentication fails
    """
    # Authenticate user
    user = await authenticate_user(credentials.username, credentials.password)
    
    if user is None:
        raise BasicAuthError("Invalid email or password")
    
    return user

async def get_current_user_optional(credentials: Optional[HTTPBasicCredentials] = Depends(security)) -> Optional[User]:
    """
    Optional authentication - returns None if no credentials provided.
    
    Args:
        credentials: HTTP Basic Auth credentials (optional)
        
    Returns:
        User object if authenticated, None if no credentials
        
    Raises:
        HTTPException: 401 only if credentials provided but invalid
    """
    if credentials is None:
        return None
    
    return await get_current_user(credentials)

def parse_basic_auth_header(authorization: str) -> Optional[Tuple[str, str]]:
    """
    Parse Basic Authentication header manually.
    
    Args:
        authorization: Authorization header value
        
    Returns:
        Tuple of (username, password) if valid, None otherwise
    """
    try:
        if not authorization.startswith('Basic '):
            return None
        
        # Extract base64 encoded credentials
        encoded_credentials = authorization[6:]  # Remove 'Basic ' prefix
        
        # Decode base64
        decoded_bytes = base64.b64decode(encoded_credentials)
        decoded_str = decoded_bytes.decode('utf-8')
        
        # Split username:password
        if ':' not in decoded_str:
            return None
        
        username, password = decoded_str.split(':', 1)  # Split only on first ':'
        
        return username.strip(), password
        
    except Exception:
        return None

# Convenience functions for manual header parsing if needed
async def authenticate_from_header(authorization_header: str) -> Optional[User]:
    """
    Authenticate user from Authorization header string.
    
    Args:
        authorization_header: Full Authorization header value
        
    Returns:
        User object if authentication successful, None otherwise
    """
    credentials = parse_basic_auth_header(authorization_header)
    if credentials is None:
        return None
    
    username, password = credentials
    return await authenticate_user(username, password)