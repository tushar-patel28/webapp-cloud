import logging
import os
import uuid
from typing import List
from fastapi import APIRouter, HTTPException, Depends, status, Path, UploadFile, File
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import boto3
from botocore.exceptions import ClientError

from database import SessionLocal, settings
from models import Product, User, Image
from schemas.image import ImageResponse
from auth import get_current_user
from core.exceptions import handle_database_error

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/product", tags=["images"])

# Allowed image extensions and MIME types
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif'}
ALLOWED_MIME_TYPES = {'image/jpeg', 'image/png', 'image/gif'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

# Initialize S3 client
s3_client = boto3.client('s3', region_name=settings.aws_region)

# Dependency to get database session
async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

def validate_image_file(file: UploadFile) -> None:
    """Validate uploaded image file."""
    # Check MIME type
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Only {', '.join(ALLOWED_MIME_TYPES)} are allowed"
        )
    
    # Check file extension
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file extension. Only {', '.join(ALLOWED_EXTENSIONS)} are allowed"
        )

async def upload_to_s3(file: UploadFile, product_id: int, image_id: int) -> tuple:
    """Upload image to S3 and return the S3 path, etag, and last_modified."""
    try:
        # Generate unique file name
        file_ext = os.path.splitext(file.filename)[1].lower()
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        s3_key = f"products/{product_id}/{unique_filename}"
        
        # Read file content
        file_content = await file.read()
        
        # Check file size
        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size exceeds maximum allowed size of {MAX_FILE_SIZE / (1024*1024):.1f} MB"
            )
        
        # Upload to S3
        s3_client.put_object(
            Bucket=settings.s3_bucket_name,
            Key=s3_key,
            Body=file_content,
            ContentType=file.content_type,
            Metadata={
                'product_id': str(product_id),
                'image_id': str(image_id),
                'original_filename': file.filename
            }
        )
        
        # Get S3 object metadata
        response = s3_client.head_object(
            Bucket=settings.s3_bucket_name,
            Key=s3_key
        )
        
        # Extract metadata
        etag = response['ETag'].strip('"')
        last_modified = response['LastModified']
        
        # Return S3 path and metadata
        s3_path = f"s3://{settings.s3_bucket_name}/{s3_key}"
        logger.info(f"Uploaded image to S3: {s3_path}")
        return s3_path, etag, last_modified
        
    except ClientError as e:
        logger.error(f"S3 upload error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to upload image to storage"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error during S3 upload: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to upload image"
        )

async def delete_from_s3(s3_path: str) -> None:
    """Delete image from S3."""
    try:
        # Extract bucket and key from S3 path
        # Format: s3://bucket-name/key
        s3_path_parts = s3_path.replace("s3://", "").split("/", 1)
        if len(s3_path_parts) != 2:
            raise ValueError("Invalid S3 path format")
        
        bucket_name, s3_key = s3_path_parts
        
        # Delete from S3
        s3_client.delete_object(
            Bucket=bucket_name,
            Key=s3_key
        )
        
        logger.info(f"Deleted image from S3: {s3_path}")
        
    except ClientError as e:
        logger.error(f"S3 delete error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to delete image from storage"
        )
    except Exception as e:
        logger.error(f"Unexpected error during S3 delete: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to delete image"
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
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Upload an image for a product. Only product owner can upload."""
    try:
        # Validate image file
        validate_image_file(file)
        
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only upload images for products that you own"
            )
        
        # Create image record (to get image_id before S3 upload)
        new_image = Image(
            product_id=product_id,
            file_name=file.filename,
            s3_bucket_path=""  # Temporary, will update after S3 upload
        )
        
        db.add(new_image)
        await db.flush()  # Get the image_id without committing
        
        # Upload to S3 and unpack the tuple
        s3_path, etag, last_modified = await upload_to_s3(file, product_id, new_image.image_id)
        
        # Update image record with S3 path and metadata
        new_image.s3_bucket_path = s3_path
        new_image.etag = etag
        new_image.last_modified = last_modified
        
        await db.commit()
        await db.refresh(new_image)
        
        logger.info(f"Created image {new_image.image_id} for product {product_id} by user {current_user.id}")
        
        return ImageResponse(
            image_id=new_image.image_id,
            product_id=new_image.product_id,
            file_name=new_image.file_name,
            date_created=new_image.date_created,
            s3_bucket_path=new_image.s3_bucket_path
        )
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error uploading image for product {product_id}: {e}")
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
    db: AsyncSession = Depends(get_db)
):
    """Get all images for a product. Public endpoint - no authentication required."""
    try:
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        
        # Get all images for the product
        images = await db.execute(
            select(Image)
            .where(Image.product_id == product_id)
            .order_by(Image.date_created.desc())
        )
        images = images.scalars().all()
        
        return [
            ImageResponse(
                image_id=img.image_id,
                product_id=img.product_id,
                file_name=img.file_name,
                date_created=img.date_created,
                s3_bucket_path=img.s3_bucket_path,
                etag=img.etag,
                last_modified=img.last_modified
            )
            for img in images
        ]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting images for product {product_id}: {e}")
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
    db: AsyncSession = Depends(get_db)
):
    """Get specific image details for a product. Public endpoint - no authentication required."""
    try:
        # Find image by ID and product ID
        image = await db.execute(
            select(Image).where(
                Image.image_id == image_id,
                Image.product_id == product_id
            )
        )
        image = image.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Image with ID {image_id} not found for product {product_id}"
            )
        
        return ImageResponse(
            image_id=image.image_id,
            product_id=image.product_id,
            file_name=image.file_name,
            date_created=image.date_created,
            s3_bucket_path=image.s3_bucket_path,
            etag=image.etag,
            last_modified=image.last_modified
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting image {image_id} for product {product_id}: {e}")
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
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete an image. Only product owner can delete."""
    try:
        # Find image by ID and product ID
        image = await db.execute(
            select(Image).where(
                Image.image_id == image_id,
                Image.product_id == product_id
            )
        )
        image = image.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Image with ID {image_id} not found for product {product_id}"
            )
        
        # Get product to check ownership
        product = await db.execute(select(Product).where(Product.id == product_id))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete images for products that you own"
            )
        
        # Delete from S3
        await delete_from_s3(image.s3_bucket_path)
        
        # Delete from database
        await db.delete(image)
        await db.commit()
        
        logger.info(f"Deleted image {image_id} for product {product_id} by user {current_user.id}")
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deleting image {image_id} for product {product_id}: {e}")
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image deletion failed due to server error"
        )