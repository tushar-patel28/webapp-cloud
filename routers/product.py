import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, status, Path
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
import boto3
from botocore.exceptions import ClientError

from database import SessionLocal, settings
from models import Product, User, Image
from schemas.product import (
    ProductCreateRequest,
    ProductUpdateRequest, 
    ProductPatchRequest,
    ProductResponse,
    ProductCreateResponse
)
from auth import get_current_user
from core.exceptions import handle_database_error

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/product", tags=["products"])

# Initialize S3 client
s3_client = boto3.client('s3', region_name=settings.aws_region)

# Dependency to get database session
async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def delete_s3_images_for_product(product_id: int, db: AsyncSession) -> None:
    """Delete all S3 images associated with a product."""
    try:
        # Get all images for the product
        images = await db.execute(
            select(Image).where(Image.product_id == product_id)
        )
        images = images.scalars().all()
        
        # Delete each image from S3
        for image in images:
            try:
                # Extract bucket and key from S3 path
                s3_path_parts = image.s3_bucket_path.replace("s3://", "").split("/", 1)
                if len(s3_path_parts) == 2:
                    bucket_name, s3_key = s3_path_parts
                    s3_client.delete_object(Bucket=bucket_name, Key=s3_key)
                    logger.info(f"Deleted S3 image: {image.s3_bucket_path}")
            except Exception as e:
                logger.error(f"Error deleting S3 image {image.s3_bucket_path}: {e}")
                # Continue deleting other images even if one fails
                
    except Exception as e:
        logger.error(f"Error retrieving images for product {product_id}: {e}")
        # Don't raise - allow product deletion to continue

@router.post("",
    response_model=ProductCreateResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Product created"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"}
    })
async def create_product(
    product_data: ProductCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new product. Requires authentication."""
    try:
        # Check if SKU already exists
        existing_product = await db.execute(
            select(Product).where(Product.sku == product_data.sku.strip())
        )
        if existing_product.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with SKU '{product_data.sku.strip()}' already exists"
            )
        
        # Create new product
        new_product = Product(
            name=product_data.name.strip(),
            description=product_data.description.strip(),
            sku=product_data.sku.strip(),
            manufacturer=product_data.manufacturer.strip(),
            quantity=product_data.quantity,
            owner_user_id=current_user.id
        )
        
        db.add(new_product)
        await db.commit()
        await db.refresh(new_product)
        
        logger.info(f"Created new product: {new_product.sku} by user {current_user.id}")
        
        return ProductCreateResponse(
            id=new_product.id,
            name=new_product.name,
            description=new_product.description,
            sku=new_product.sku,
            manufacturer=new_product.manufacturer,
            quantity=new_product.quantity,
            date_added=new_product.date_added,
            date_last_updated=new_product.date_last_updated,
            owner_user_id=new_product.owner_user_id
        )
        
    except IntegrityError as e:
        await db.rollback()
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        if "sku" in error_msg.lower() or "unique" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with SKU '{product_data.sku.strip()}' already exists"
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product creation failed due to data constraint violation"
        )
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error creating product: {e}")
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product creation failed due to server error"
        )

@router.get("/{productId}",
    response_model=ProductResponse,
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not Found"}
    })
async def get_product(
    productId: int = Path(..., description="Product ID"),
    db: AsyncSession = Depends(get_db)
):
    """Get product information by product ID. Public endpoint - no authentication required."""
    try:
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        return ProductResponse(
            id=product.id,
            name=product.name,
            description=product.description,
            sku=product.sku,
            manufacturer=product.manufacturer,
            quantity=product.quantity,
            date_added=product.date_added,
            date_last_updated=product.date_last_updated,
            owner_user_id=product.owner_user_id
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting product {productId}: {e}")
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to retrieve product information"
        )

@router.put("/{productId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "No Content"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not Found"}
    })
async def update_product_put(
    productId: int = Path(..., description="Product ID"),
    product_updates: ProductUpdateRequest = ...,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product information using PUT (complete replacement - all fields required)."""
    try:
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update products that you own"
            )
        
        # Check if SKU already exists for a different product
        if product_updates.sku.strip() != product.sku:
            existing_product = await db.execute(
                select(Product).where(
                    Product.sku == product_updates.sku.strip(),
                    Product.id != productId
                )
            )
            if existing_product.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Product with SKU '{product_updates.sku.strip()}' already exists"
                )
        
        # Update all fields (complete replacement)
        product.name = product_updates.name.strip()
        product.description = product_updates.description.strip()
        product.sku = product_updates.sku.strip()
        product.manufacturer = product_updates.manufacturer.strip()
        product.quantity = product_updates.quantity
        product.date_last_updated = datetime.now(timezone.utc)
        
        db.add(product)
        await db.commit()
        
        logger.info(f"Updated product {productId} by user {current_user.id}")
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error updating product {productId}: {e}")
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product update failed due to server error"
        )

@router.patch("/{productId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "No Content"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not Found"}
    })
async def update_product_patch(
    productId: int = Path(..., description="Product ID"),
    product_updates: ProductPatchRequest = ...,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product information using PATCH (partial update - only provided fields updated)."""
    try:
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update products that you own"
            )
        
        # Track if any field was actually updated
        updated = False
        
        # Update only provided fields (partial update)
        if product_updates.name is not None:
            product.name = product_updates.name.strip()
            updated = True
            
        if product_updates.description is not None:
            product.description = product_updates.description.strip()
            updated = True
            
        if product_updates.sku is not None:
            # Check if SKU already exists for a different product
            if product_updates.sku.strip() != product.sku:
                existing_product = await db.execute(
                    select(Product).where(
                        Product.sku == product_updates.sku.strip(),
                        Product.id != productId
                    )
                )
                if existing_product.scalar_one_or_none():
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Product with SKU '{product_updates.sku.strip()}' already exists"
                    )
            product.sku = product_updates.sku.strip()
            updated = True
            
        if product_updates.manufacturer is not None:
            product.manufacturer = product_updates.manufacturer.strip()
            updated = True
            
        if product_updates.quantity is not None:
            product.quantity = product_updates.quantity
            updated = True
        
        # Return 400 if no fields were provided to update
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one field must be provided for update"
            )
        
        # Update timestamp
        product.date_last_updated = datetime.now(timezone.utc)
        
        db.add(product)
        await db.commit()
        
        logger.info(f"Patched product {productId} by user {current_user.id}")
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error patching product {productId}: {e}")
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product update failed due to server error"
        )

@router.delete("/{productId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "No Content"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not Found"}
    })
async def delete_product(
    productId: int = Path(..., description="Product ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a product. Only the product owner can delete."""
    try:
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete products that you own"
            )
        
        # Delete all S3 images for this product BEFORE deleting from database
        await delete_s3_images_for_product(productId, db)
        
        # Delete product (cascade will delete image records from DB)
        await db.delete(product)
        await db.commit()
        
        logger.info(f"Deleted product {productId} and all associated images by user {current_user.id}")
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deleting product {productId}: {e}")
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product deletion failed due to server error"
        )