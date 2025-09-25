import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends, status, Path
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import User
from schemas.user import (
    UserCreateRequest, 
    UserUpdateRequest, 
    UserResponse, 
    UserCreateResponse,
    ErrorResponse
)
from auth import get_current_user, hash_password
from core.exceptions import handle_database_error

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/user", tags=["users"])

# Dependency to get database session
async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

@router.post("", 
    response_model=UserCreateResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "User created"},
        400: {"description": "Bad Request"}
    })
async def create_user(
    user_data: UserCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """Create a new user account."""
    try:
        # Check if user already exists
        existing_user = await db.execute(
            select(User).where(User.username == user_data.username.lower())
        )
        if existing_user.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Bad Request"
            )
        
        # Hash the password
        hashed_password = hash_password(user_data.password)
        
        # Create new user
        new_user = User(
            username=user_data.username.lower().strip(),
            password=hashed_password,
            first_name=user_data.first_name.strip(),
            last_name=user_data.last_name.strip(),
        )
        
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        
        logger.info(f"Created new user: {new_user.username}")
        
        return UserCreateResponse(
            id=new_user.id,
            first_name=new_user.first_name,
            last_name=new_user.last_name,
            username=new_user.username,
            account_created=new_user.account_created,
            account_updated=new_user.account_updated
        )
        
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error creating user: {e}")
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )

@router.get("/{userId}",
    response_model=UserResponse,
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not Found"}
    })
async def get_user(
    userId: int = Path(..., description="User ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get user information by user ID. User can only access their own information."""
    try:
        # Find user by ID
        user = await db.execute(select(User).where(User.id == userId))
        user = user.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Not Found"
            )
        
        # Check if the authenticated user is accessing their own data
        if current_user.id != userId:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
            )
        
        return UserResponse(
            id=user.id,
            first_name=user.first_name,
            last_name=user.last_name,
            username=user.username,
            account_created=user.account_created,
            account_updated=user.account_updated
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user {userId}: {e}")
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )

@router.put("/{userId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "No Content"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not Found"}
    })
async def update_user(
    userId: int = Path(..., description="User ID"),
    user_updates: UserUpdateRequest = ...,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update user account information. User can only update their own information."""
    try:
        # Find user by ID first  
        user_query = await db.execute(select(User).where(User.id == userId))
        target_user = user_query.scalar_one_or_none()
        
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Not Found"
            )
        
        # Check if the authenticated user is updating their own data
        if current_user.id != userId:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
            )
        
        # Update all fields using target_user (from current session)
        target_user.first_name = user_updates.first_name.strip()
        target_user.last_name = user_updates.last_name.strip()
        
        # Update password
        hashed_password = hash_password(user_updates.password)
        target_user.password = hashed_password
        
        # Update username if different
        if user_updates.username.lower().strip() != target_user.username:
            # Check if username already exists
            existing_user = await db.execute(
                select(User).where(
                    User.username == user_updates.username.lower(),
                    User.id != userId
                )
            )
            if existing_user.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Bad Request"
                )
            target_user.username = user_updates.username.lower().strip()
        
        # Update the account_updated timestamp
        target_user.account_updated = datetime.now(timezone.utc)
        
        # Save changes using target_user (FIXED)
        db.add(target_user)
        await db.commit()
        
        logger.info(f"Updated user: {target_user.username}")
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error updating user {userId}: {e}")
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )