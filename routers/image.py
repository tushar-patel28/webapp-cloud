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
            detail=f"Invalid file type. Only {', '.join(ALLOWED_MIME_TYPES)} allowed"
        )
    
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid extension. Only {', '.join(ALLOWED_EXTENSIONS)} allowed"
        )

@router.post("/{product_id}/image",
    response_model=ImageResponse,
    status_code=status.HTTP_201_CREATED)
async def upload_product_image(
    product_id: int = Path(...),
    file: UploadFile = File(...),
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Upload image for a product."""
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
            raise HTTPException(status_code=404, detail="Product not found")
        
        if product.owner_user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Forbidden")
        
        # Read and validate file content
        file_content = await file.read()
        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File exceeds {MAX_FILE_SIZE / (1024*1024):.1f} MB"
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
            
            logger.info(f"Uploaded image {new_image.image_id} for product {product_id}")
            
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
            logger.error(f"S3 upload failed: {str(e)}", exc_info=True)
            raise HTTPException(status_code=503, detail="Failed to upload to storage")
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.image.error")
        logger.error(f"Error uploading image: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(status_code=400, detail="Upload failed")

@router.get("/{product_id}/image",
    response_model=List[ImageResponse])
async def get_all_product_images(
    product_id: int = Path(...),
    request: Request = None,
    db: AsyncSession = Depends(get_db)
):
    """Get all images for a product."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        start_time = time.time()
        images = await db.execute(
            select(Image)
            .where(Image.product_id == product_id)
            .order_by(Image.date_created.desc())
        )
        images = images.scalars().all()
        statsd.timing("db.image.select.duration", (time.time() - start_time) * 1000)
        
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
        logger.error(f"Error getting images: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(status_code=400, detail="Failed to get images")

@router.get("/{product_id}/image/{image_id}",
    response_model=ImageResponse)
async def get_product_image(
    product_id: int = Path(...),
    image_id: int = Path(...),
    request: Request = None,
    db: AsyncSession = Depends(get_db)
):
    """Get specific image details."""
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
            raise HTTPException(status_code=404, detail="Image not found")
        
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
        logger.error(f"Error getting image: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(status_code=400, detail="Failed to get image")

@router.delete("/{product_id}/image/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT)
async def delete_product_image(
    product_id: int = Path(...),
    image_id: int = Path(...),
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete an image."""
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
            raise HTTPException(status_code=404, detail="Image not found")
        
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        if product.owner_user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Forbidden")
        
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
        
        logger.info(f"Deleted image {image_id} for product {product_id}")
        return Response(status_code=204)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.image.delete.error")
        logger.error(f"Error deleting image: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(status_code=400, detail="Delete failed")