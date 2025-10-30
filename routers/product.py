import logging
import time
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends, status, Path, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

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
from middleware.s3_metrics import S3ClientWithMetrics

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/product", tags=["products"])

async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def delete_s3_images_for_product(product_id: int, db: AsyncSession, s3_client: S3ClientWithMetrics) -> None:
    """Delete all S3 images associated with a product."""
    try:
        start_time = time.time()
        images = await db.execute(
            select(Image).where(Image.product_id == product_id)
        )
        images = images.scalars().all()
        
        for image in images:
            try:
                # Extract key from S3 path
                s3_path_parts = image.s3_bucket_path.replace("s3://", "").split("/", 1)
                if len(s3_path_parts) == 2:
                    _, s3_key = s3_path_parts
                    s3_client.delete_file(s3_key)
            except Exception as e:
                logger.error(f"Error deleting S3 image {image.s3_bucket_path}: {str(e)}")
                
    except Exception as e:
        logger.error(f"Error retrieving images for product {product_id}: {str(e)}")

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
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new product. Requires authentication."""
    statsd = request.app.state.statsd
    
    try:
        # Track DB query - check existing product
        start_time = time.time()
        existing_product = await db.execute(
            select(Product).where(Product.sku == product_data.sku.strip())
        )
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if existing_product.scalar_one_or_none():
            request.state.log_message = f"Product creation failed - SKU '{product_data.sku.strip()}' already exists"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with SKU '{product_data.sku.strip()}' already exists"
            )
        
        # Track DB query - insert product
        start_time = time.time()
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
        statsd.timing("db.product.insert.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Product created successfully - SKU: {new_product.sku} by user {current_user.id}"
        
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
        statsd.incr("db.product.insert.error")
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        if "sku" in error_msg.lower():
            request.state.log_message = f"Product creation failed - SKU constraint violation: {product_data.sku.strip()}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with SKU '{product_data.sku.strip()}' already exists"
            )
        request.state.log_message = f"Product creation failed - Data constraint violation: {str(e)}"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product creation failed due to data constraint violation"
        )
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.product.error")
        request.state.log_message = f"Product creation failed - Server error: {str(e)}"
        logger.error(f"Product creation failed: {str(e)}", exc_info=True)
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
    request: Request = None,
    db: AsyncSession = Depends(get_db)
):
    """Get product information by product ID. Public endpoint - no authentication required."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            request.state.log_message = f"Get product failed - Product {productId} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        request.state.log_message = f"Product {productId} retrieved successfully"
        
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
        statsd.incr("db.product.error")
        request.state.log_message = f"Get product {productId} failed - Server error: {str(e)}"
        logger.error(f"Get Product failed: {str(e)}", exc_info=True)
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
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product information using PUT (complete replacement - all fields required)."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            request.state.log_message = f"Product update failed - Product {productId} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        if product.owner_user_id != current_user.id:
            request.state.log_message = f"Product update forbidden - User {current_user.id} does not own product {productId}"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update products that you own"
            )
        
        if product_updates.sku.strip() != product.sku:
            existing = await db.execute(
                select(Product).where(
                    Product.sku == product_updates.sku.strip(),
                    Product.id != productId
                )
            )
            if existing.scalar_one_or_none():
                request.state.log_message = f"Product update failed - SKU '{product_updates.sku.strip()}' already exists"
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Product with SKU '{product_updates.sku.strip()}' already exists"
                )
        
        product.name = product_updates.name.strip()
        product.description = product_updates.description.strip()
        product.sku = product_updates.sku.strip()
        product.manufacturer = product_updates.manufacturer.strip()
        product.quantity = product_updates.quantity
        product.date_last_updated = datetime.now(timezone.utc)
        
        start_time = time.time()
        db.add(product)
        await db.commit()
        statsd.timing("db.product.update.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Product {productId} updated successfully (PUT) by user {current_user.id}"
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.product.update.error")
        request.state.log_message = f"Product {productId} update failed - Server error: {str(e)}"
        logger.error(f"Update Product failed: {str(e)}", exc_info=True)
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
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product information using PATCH (partial update - only provided fields updated)."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            request.state.log_message = f"Product patch failed - Product {productId} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        if product.owner_user_id != current_user.id:
            request.state.log_message = f"Product patch forbidden - User {current_user.id} does not own product {productId}"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update products that you own"
            )
        
        updated = False
        
        if product_updates.name is not None:
            product.name = product_updates.name.strip()
            updated = True
        if product_updates.description is not None:
            product.description = product_updates.description.strip()
            updated = True
        if product_updates.sku is not None:
            if product_updates.sku.strip() != product.sku:
                existing = await db.execute(
                    select(Product).where(
                        Product.sku == product_updates.sku.strip(),
                        Product.id != productId
                    )
                )
                if existing.scalar_one_or_none():
                    request.state.log_message = f"Product patch failed - SKU '{product_updates.sku.strip()}' already exists"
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
        
        if not updated:
            request.state.log_message = f"Product patch failed - No fields provided for update"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one field must be provided for update"
            )
        
        product.date_last_updated = datetime.now(timezone.utc)
        
        start_time = time.time()
        db.add(product)
        await db.commit()
        statsd.timing("db.product.update.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Product {productId} patched successfully by user {current_user.id}"
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.product.update.error")
        request.state.log_message = f"Product {productId} patch failed - Server error: {str(e)}"
        logger.error(f"Product Patch failed: {str(e)}", exc_info=True)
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
    request: Request = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a product. Only the product owner can delete."""
    statsd = request.app.state.statsd
    
    try:
        start_time = time.time()
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        statsd.timing("db.product.select.duration", (time.time() - start_time) * 1000)
        
        if not product:
            request.state.log_message = f"Product delete failed - Product {productId} not found"
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {productId} not found"
            )
        
        if product.owner_user_id != current_user.id:
            request.state.log_message = f"Product delete forbidden - User {current_user.id} does not own product {productId}"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete products that you own"
            )
        
        # Delete S3 images
        s3_client = S3ClientWithMetrics(statsd, settings.s3_bucket_name, settings.aws_region)
        await delete_s3_images_for_product(productId, db, s3_client)
        
        # Delete product from DB
        start_time = time.time()
        await db.delete(product)
        await db.commit()
        statsd.timing("db.product.delete.duration", (time.time() - start_time) * 1000)
        
        request.state.log_message = f"Product {productId} and associated images deleted successfully by user {current_user.id}"
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        statsd.incr("db.product.delete.error")
        request.state.log_message = f"Product {productId} delete failed - Server error: {str(e)}"
        logger.error(f"Product Delete failed: {str(e)}", exc_info=True)
        handle_database_error(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product deletion failed due to server error"
        )