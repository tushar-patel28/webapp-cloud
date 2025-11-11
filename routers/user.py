import logging
import time
import json
import boto3
import uuid
import os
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
sns_client = boto3.client('sns', region_name=os.getenv('AWS_REGION', 'us-east-1'))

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
        
        # Generate verification token
        verification_token = str(uuid.uuid4())
        new_user.verification_token = verification_token
        new_user.token_created_at = datetime.now(timezone.utc)
        await db.commit()
        
        # Publish SNS message for email verification
        try:
            sns_topic_arn = os.getenv('SNS_TOPIC_ARN')
            if sns_topic_arn:
                domain = request.headers.get('host', os.getenv('DOMAIN_NAME', 'dev.pateltushar.me'))
                message = {
                    "email": new_user.username,
                    "token": verification_token,
                    "first_name": new_user.first_name,
                    "domain": domain
                }
                
                sns_client.publish(
                    TopicArn=sns_topic_arn,
                    Message=json.dumps(message)
                )
                logger.info(f"SNS message published for user {new_user.username}")
        except Exception as e:
            logger.error(f"Failed to publish SNS message: {str(e)}")
            # Don't fail user creation if SNS fails
        
        request.state.log_message = f"User created successfully - Email: {new_user.username}"
        
        return UserCreateResponse(
            id=new_user.id,
            first_name=new_user.first_name,
            last_name=new_user.last_name,
            username=new_user.username,
            account_created=new_user.account_created,
            account_updated=new_user.account_updated,
            email_verified=new_user.email_verified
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
        
@router.get("/verify",
    status_code=status.HTTP_200_OK)
async def verify_email(
    email: str,
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Verify user email address with token."""
    statsd = request.app.state.statsd
    
    try:
        # Find user by email
        start_time = time.time()
        user_query = await db.execute(
            select(User).where(User.username == email.lower())
        )
        user = user_query.scalar_one_or_none()
        statsd.timing("db.user.select.duration", (time.time() - start_time) * 1000)
        
        if not user:
            request.state.log_message = f"Email verification failed - User not found: {email}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid email or token"
            )
        
        # Check if already verified
        if user.email_verified:
            request.state.log_message = f"Email already verified: {email}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already verified"
            )
        
        # Validate token
        if user.verification_token != token:
            request.state.log_message = f"Email verification failed - Invalid token for: {email}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid email or token"
            )
        
        # Check token expiry (2 minutes)
        if user.token_created_at:
            token_age = (datetime.now(timezone.utc) - user.token_created_at).total_seconds()
            if token_age > 120:  # 2 minutes in seconds
                request.state.log_message = f"Email verification failed - Token expired for: {email}"
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Verification link has expired"
                )
        
        # Mark email as verified
        user.email_verified = True
        user.verification_token = None
        user.token_created_at = None
        
        start_time = time.time()
        await db.commit()
        statsd.timing("db.user.update.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Email verified successfully: {email}"
        
        return {"message": "Email verified successfully"}
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.user.verify.error")
        request.state.log_message = f"Email verification failed - Server error: {str(e)}"
        logger.error(f"Email verification failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email verification failed"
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
            account_updated=user.account_updated,
            email_verified=user.email_verified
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