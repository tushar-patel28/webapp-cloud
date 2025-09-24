import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, status, Path
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import Product, User
from schemas.product import (
    ProductCreateRequest,
    ProductUpdateRequest, 
    ProductResponse,
    ProductCreateResponse
)
from auth import get_current_user
from core.exceptions import handle_database_error

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/product", tags=["products"])

# Dependency to get database session
async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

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
                detail="Bad Request"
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
        logger.error(f"Error creating product: {e}")
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )

@router.get("/{productId}",
    response_model=ProductResponse,
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"}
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
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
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
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )

@router.put("/{productId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "No Content"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"}
    })
async def update_product_put(
    productId: int = Path(..., description="Product ID"),
    product_updates: ProductUpdateRequest = ...,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product information using PUT. Only the product owner can update."""
    try:
        # Find product by ID
        product = await db.execute(select(Product).where(Product.id == productId))
        product = product.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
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
                    detail="Bad Request"
                )
        
        # Update all fields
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
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )

@router.patch("/{productId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "No Content"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"}
    })
async def update_product_patch(
    productId: int = Path(..., description="Product ID"),
    product_updates: ProductUpdateRequest = ...,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product information using PATCH. Only the product owner can update."""
    return await update_product_put(productId, product_updates, current_user, db)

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
                detail="Not Found"
            )
        
        # Check if current user is the owner
        if product.owner_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
            )
        
        await db.delete(product)
        await db.commit()
        
        logger.info(f"Deleted product {productId} by user {current_user.id}")
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deleting product {productId}: {e}")
        handle_database_error(e)  # Will raise 503 for DB connection errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad Request"
        )