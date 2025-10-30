import logging
import os
import time
import uuid
from typing import List
from fastapi import APIRouter, HTTPException, Depends, status, Path, UploadFile, File, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import SessionLocal, settings
from models import Product, User, Image
from schemas.image import ImageResponse
from auth import get_current_user
from core.exceptions import handle_database_error
from middleware.s3_metrics import S3ClientWithMetrics

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/product", tags=["images"])

ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif'}
ALLOWED_MIME_TYPES = {'image/jpeg', 'image/png', 'image/gif'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

def validate_image_file(file: UploadFile) -> None:
    """Validate uploaded image file."""
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Only {', '.join(ALLOWED_MIME_TYPES)} are allowed"
        )
    
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file extension. Only {', '.join(ALLOWED_EXTENSIONS)} are allowed"
        )

@router.post("/{product_id}/image",
    response_model=ImageResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Image uploaded successfully"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Product not found"}
    })
async def upload_product_image(
    product_id: int = Path(..., description="Product ID"),
    file: UploadFile = File(..., description="Image file to upload"),
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Upload an image for a product. Only product owner can upload."""
    statsd = request.app.state.statsd
    s3_client = S3ClientWithMetrics(statsd, settings.s3_bucket_name, settings.aws_region)
    
    try:
        validate_image_file(file)
        
        # Track DB query - get product
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            request.state.log_message = f"Image upload failed - Product {product_id} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        
        if product.owner_user_id != current_user.id:
            request.state.log_message = f"Image upload forbidden - User {current_user.id} does not own product {product_id}"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only upload images for products that you own"
            )
        
        # Read and validate file content
        file_content = await file.read()
        if len(file_content) > MAX_FILE_SIZE:
            request.state.log_message = f"Image upload failed - File size exceeds {MAX_FILE_SIZE / (1024*1024):.1f} MB limit"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size exceeds maximum allowed size of {MAX_FILE_SIZE / (1024*1024):.1f} MB"
            )
        
        # Create image record
        start_time = time.time()
        new_image = Image(
            product_id=product_id,
            file_name=file.filename,
            s3_bucket_path=""
        )
        db.add(new_image)
        await db.flush()
        statsd.timing("db.image.insert.duration", (time.time() - start_time) * 1000)
        
        # Generate S3 key
        file_ext = os.path.splitext(file.filename)[1].lower()
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        s3_key = f"products/{product_id}/{unique_filename}"
        
        # Upload to S3 (metrics tracked inside S3ClientWithMetrics)
        try:
            # Create BytesIO object for upload
            from io import BytesIO
            file_obj = BytesIO(file_content)
            s3_url = s3_client.upload_file(file_obj, s3_key, file.content_type)
            
            # Get metadata from S3
            response = s3_client.s3_client.head_object(
                Bucket=settings.s3_bucket_name,
                Key=s3_key
            )
            etag = response['ETag'].strip('"')
            last_modified = response['LastModified']
            
            # Update image record with S3 info
            s3_path = f"s3://{settings.s3_bucket_name}/{s3_key}"
            new_image.s3_bucket_path = s3_path
            new_image.etag = etag
            new_image.last_modified = last_modified
            
            await db.commit()
            await db.refresh(new_image)
            
            request.state.log_message = f"Image {new_image.image_id} uploaded successfully for product {product_id} by user {current_user.id}"
            
            return ImageResponse(
                image_id=new_image.image_id,
                product_id=new_image.product_id,
                file_name=new_image.file_name,
                date_created=new_image.date_created,
                s3_bucket_path=new_image.s3_bucket_path
            )
            
        except Exception as e:
            # Rollback DB if S3 upload fails
            await db.rollback()
            statsd.incr("s3.upload.error")
            request.state.log_message = f"Image upload failed - S3 upload error: {str(e)}"
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to upload image to storage"
            )
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.image.error")
        request.state.log_message = f"Image upload failed for product {product_id} - Server error: {str(e)}"
        logger.error(f"Image Upload failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image upload failed due to server error"
        )

@router.get("/{product_id}/image",
    response_model=List[ImageResponse],
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Product not found"}
    })
async def get_all_product_images(
    product_id: int = Path(..., description="Product ID"),
    request: Request = None,
    db: AsyncSession = Depends(get_db)
):
    """Get all images for a product. Public endpoint - no authentication required."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            request.state.log_message = f"Get images failed - Product {product_id} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        
        start_time = time.time()
        images = await db.execute(
            select(Image)
            .where(Image.product_id == product_id)
            .order_by(Image.date_created.desc())
        )
        images = images.scalars().all()
        statsd.timing("db.image.select.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Retrieved {len(images)} images for product {product_id}"
        
        return [
            ImageResponse(
                image_id=img.image_id,
                product_id=img.product_id,
                file_name=img.file_name,
                date_created=img.date_created,
                s3_bucket_path=img.s3_bucket_path
            )
            for img in images
        ]
        
    except HTTPException:
        raise
    except Exception as e:
        statsd.incr("db.image.error")
        request.state.log_message = f"Get images failed for product {product_id} - Server error: {str(e)}"
        logger.error(f"Image get failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to retrieve product images"
        )

@router.get("/{product_id}/image/{image_id}",
    response_model=ImageResponse,
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Image not found"}
    })
async def get_product_image(
    product_id: int = Path(..., description="Product ID"),
    image_id: int = Path(..., description="Image ID"),
    request: Request = None,
    db: AsyncSession = Depends(get_db)
):
    """Get specific image details for a product. Public endpoint - no authentication required."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        image = await db.execute(
            select(Image).where(
                Image.image_id == image_id,
                Image.product_id == product_id
            )
        )
        image = image.scalar_one_or_none()
        statsd.timing("db.image.select.duration", (time.time() - start_time) * 1000)
        
        if not image:
            request.state.log_message = f"Get image failed - Image {image_id} not found for product {product_id}"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Image with ID {image_id} not found for product {product_id}"
            )
        
        request.state.log_message = f"Retrieved image {image_id} for product {product_id}"
        
        return ImageResponse(
            image_id=image.image_id,
            product_id=image.product_id,
            file_name=image.file_name,
            date_created=image.date_created,
            s3_bucket_path=image.s3_bucket_path
        )
        
    except HTTPException:
        raise
    except Exception as e:
        statsd.incr("db.image.error")
        request.state.log_message = f"Get image {image_id} failed for product {product_id} - Server error: {str(e)}"
        logger.error(f"Get Image failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to retrieve image information"
        )

@router.delete("/{product_id}/image/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Image deleted successfully"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Image not found"}
    })
async def delete_product_image(
    product_id: int = Path(..., description="Product ID"),
    image_id: int = Path(..., description="Image ID"),
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete an image. Only product owner can delete."""
    statsd = request.app.state.statsd
    s3_client = S3ClientWithMetrics(statsd, settings.s3_bucket_name, settings.aws_region)
    
    try:
        start_time = time.time()
        image = await db.execute(
            select(Image).where(
                Image.image_id == image_id,
                Image.product_id == product_id
            )
        )
        image = image.scalar_one_or_none()
        statsd.timing("db.image.select.duration", (time.time() - start_time) * 1000)
        
        if not image:
            request.state.log_message = f"Delete image failed - Image {image_id} not found for product {product_id}"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Image with ID {image_id} not found for product {product_id}"
            )
        
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        
        if not product:
            request.state.log_message = f"Delete image failed - Product {product_id} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        
        if product.owner_user_id != current_user.id:
            request.state.log_message = f"Delete image forbidden - User {current_user.id} does not own product {product_id}"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete images for products that you own"
            )
        
        # Extract S3 key and delete
        s3_path_parts = image.s3_bucket_path.replace("s3://", "").split("/", 1)
        if len(s3_path_parts) == 2:
            _, s3_key = s3_path_parts
            s3_client.delete_file(s3_key)
        
        # Delete from DB
        start_time = time.time()
        await db.delete(image)
        await db.commit()
        statsd.timing("db.image.delete.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Image {image_id} deleted successfully for product {product_id} by user {current_user.id}"
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.image.delete.error")
        request.state.log_message = f"Delete image {image_id} failed for product {product_id} - Server error: {str(e)}"
        logger.error(f"Image Delete failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image deletion failed due to server error"
        )