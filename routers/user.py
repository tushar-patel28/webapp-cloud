import logging
import time
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends, status, Path, Request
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
    UserCreateResponse
)
from auth import get_current_user, hash_password
from core.exceptions import handle_database_error

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/user", tags=["users"])

async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

@router.post("", 
    response_model=UserCreateResponse,
    status_code=status.HTTP_201_CREATED)
async def create_user(
    user_data: UserCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Create a new user account."""
    statsd = request.app.state.statsd
    
    try:
        # Track DB query - check existing user
        start_time = time.time()
        existing_user = await db.execute(
            select(User).where(User.username == user_data.username.lower())
        )
        statsd.timing("db.user.select.duration", (time.time() - start_time) * 1000)
        
        if existing_user.scalar_one_or_none():
            request.state.log_message = f"User creation failed - Email '{user_data.username}' already exists"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with email address '{user_data.username}' already exists"
            )
        
        # Hash password
        hashed_password = hash_password(user_data.password)
        
        # Track DB query - insert user
        start_time = time.time()
        new_user = User(
            username=user_data.username.lower().strip(),
            password=hashed_password,
            first_name=user_data.first_name.strip(),
            last_name=user_data.last_name.strip(),
        )
        
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        statsd.timing("db.user.insert.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"User created successfully - Email: {new_user.username}"
        
        return UserCreateResponse(
            id=new_user.id,
            first_name=new_user.first_name,
            last_name=new_user.last_name,
            username=new_user.username,
            account_created=new_user.account_created,
            account_updated=new_user.account_updated
        )
        
    except IntegrityError as e:
        await db.rollback()
        statsd.incr("db.user.insert.error")
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        if "username" in error_msg.lower() or "unique" in error_msg.lower():
            request.state.log_message = f"User creation failed - Email constraint violation: {user_data.username}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with email address '{user_data.username}' already exists"
            )
        request.state.log_message = f"User creation failed - Data constraint violation: {str(e)}"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User creation failed due to data constraint violation"
        )
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.user.error")
        request.state.log_message = f"User creation failed - Server error: {str(e)}"
        logger.error(f"User creation failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User creation failed due to server error"
        )

@router.get("/{userId}",
    response_model=UserResponse)
async def get_user(
    userId: int = Path(..., description="User ID"),
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get user information by user ID."""
    statsd = request.app.state.statsd
    
    try:
        # Track DB query
        start_time = time.time()
        user = await db.execute(select(User).where(User.id == userId))
        user = user.scalar_one_or_none()
        statsd.timing("db.user.select.duration", (time.time() - start_time) * 1000)
        
        if not user:
            request.state.log_message = f"Get user failed - User {userId} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with ID {userId} not found"
            )
        
        if current_user.id != userId:
            request.state.log_message = f"Get user forbidden - User {current_user.id} cannot access user {userId} information"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own user information"
            )
        
        request.state.log_message = f"User {userId} information retrieved successfully"
        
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
        statsd.incr("db.user.error")
        request.state.log_message = f"Get user {userId} failed - Server error: {str(e)}"
        logger.error(f"Get User failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to retrieve user information"
        )

@router.put("/{userId}",
    status_code=status.HTTP_204_NO_CONTENT)
async def update_user(
    userId: int = Path(..., description="User ID"),
    user_updates: UserUpdateRequest = ...,
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update user account information."""
    statsd = request.app.state.statsd
    
    try:
        # Track DB query - select user
        start_time = time.time()
        user_query = await db.execute(select(User).where(User.id == userId))
        target_user = user_query.scalar_one_or_none()
        statsd.timing("db.user.select.duration", (time.time() - start_time) * 1000)
        
        if not target_user:
            request.state.log_message = f"User update failed - User {userId} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with ID {userId} not found"
            )
        
        if current_user.id != userId:
            request.state.log_message = f"User update forbidden - User {current_user.id} cannot update user {userId}"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own user information"
            )
        
        if user_updates.username is not None:
            if user_updates.username.lower().strip() != target_user.username:
                request.state.log_message = f"User update failed - Username change not allowed"
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username cannot be changed"
                )
        
        # Update fields
        target_user.first_name = user_updates.first_name.strip()
        target_user.last_name = user_updates.last_name.strip()
        target_user.password = hash_password(user_updates.password)
        target_user.account_updated = datetime.now(timezone.utc)
        
        # Track DB query - update user
        start_time = time.time()
        db.add(target_user)
        await db.commit()
        statsd.timing("db.user.update.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"User {userId} updated successfully - Email: {target_user.username}"
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.user.update.error")
        request.state.log_message = f"User {userId} update failed - Server error: {str(e)}"
        logger.error(f"User update failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User update failed due to server error"
        )