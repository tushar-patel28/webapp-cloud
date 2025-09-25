from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, validator

class ProductCreateRequest(BaseModel):
    """Request model for creating a new product."""
    
    name: str = Field(..., min_length=1, max_length=255, description="Product name")
    description: str = Field(..., min_length=1, max_length=1000, description="Product description") 
    sku: str = Field(..., min_length=1, max_length=100, description="Product SKU (must be unique)")
    manufacturer: str = Field(..., min_length=1, max_length=255, description="Product manufacturer")
    quantity: int = Field(..., ge=0, le=100, description="Product quantity (must be between 0 and 100)")

    @validator('quantity')
    def validate_quantity_range(cls, v):
        """Validate quantity is within acceptable range."""
        if v < 0:
            raise ValueError('Product quantity cannot be negative')
        if v > 100:
            raise ValueError('Product quantity cannot exceed 100 units')
        return v

    @validator('name', 'description', 'sku', 'manufacturer')
    def fields_must_not_be_empty(cls, v):
        """Ensure string fields are not empty after stripping."""
        v = v.strip()
        if not v:
            raise ValueError('Field cannot be empty or just whitespace')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "name": "string",
                "description": "string", 
                "sku": "string",
                "manufacturer": "string",
                "quantity": 1
            }
        }

class ProductUpdateRequest(BaseModel):
    """Request model for updating a product (PUT) - all fields required."""
    
    name: str = Field(..., min_length=1, max_length=255, description="Product name")
    description: str = Field(..., min_length=1, max_length=1000, description="Product description")
    sku: str = Field(..., min_length=1, max_length=100, description="Product SKU (must be unique)")
    manufacturer: str = Field(..., min_length=1, max_length=255, description="Product manufacturer") 
    quantity: int = Field(..., ge=0, le=100, description="Product quantity (must be between 0 and 100)")

    @validator('quantity')
    def validate_quantity_range(cls, v):
        """Validate quantity is within acceptable range."""
        if v < 0:
            raise ValueError('Product quantity cannot be negative')
        if v > 100:
            raise ValueError('Product quantity cannot exceed 100 units')
        return v

    @validator('name', 'description', 'sku', 'manufacturer')
    def fields_must_not_be_empty(cls, v):
        """Ensure string fields are not empty after stripping."""
        v = v.strip()
        if not v:
            raise ValueError('Field cannot be empty or just whitespace')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "name": "string",
                "description": "string",
                "sku": "string", 
                "manufacturer": "string",
                "quantity": 1
            }
        }

class ProductPatchRequest(BaseModel):
    """Request model for partially updating a product (PATCH) - all fields optional."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Product name")
    description: Optional[str] = Field(None, min_length=1, max_length=1000, description="Product description")
    sku: Optional[str] = Field(None, min_length=1, max_length=100, description="Product SKU (must be unique)")
    manufacturer: Optional[str] = Field(None, min_length=1, max_length=255, description="Product manufacturer") 
    quantity: Optional[int] = Field(None, ge=0, le=100, description="Product quantity (must be between 0 and 100)")

    @validator('quantity')
    def validate_quantity_range(cls, v):
        """Validate quantity is within acceptable range if provided."""
        if v is not None:
            if v < 0:
                raise ValueError('Product quantity cannot be negative')
            if v > 100:
                raise ValueError('Product quantity cannot exceed 100 units')
        return v

    @validator('name', 'description', 'sku', 'manufacturer')
    def fields_must_not_be_empty(cls, v):
        """Ensure string fields are not empty after stripping if provided."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError('Field cannot be empty or just whitespace')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "name": "string",
                "description": "string",
                "sku": "string", 
                "manufacturer": "string",
                "quantity": 1
            }
        }

class ProductResponse(BaseModel):
    """Response model for product information."""
    
    id: int = Field(..., description="Product ID")
    name: str = Field(..., description="Product name")
    description: str = Field(..., description="Product description")
    sku: str = Field(..., description="Product SKU")
    manufacturer: str = Field(..., description="Product manufacturer")
    quantity: int = Field(..., description="Product quantity")
    date_added: datetime = Field(..., description="Product creation timestamp")
    date_last_updated: datetime = Field(..., description="Product last updated timestamp")
    owner_user_id: int = Field(..., description="ID of the user who owns this product")

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "name": "string",
                "description": "string",
                "sku": "string",
                "manufacturer": "string", 
                "quantity": 1,
                "date_added": "2016-08-29T09:12:33.001Z",
                "date_last_updated": "2016-09-29T09:12:33.001Z",
                "owner_user_id": 10
            }
        }

class ProductCreateResponse(ProductResponse):
    """Response model for product creation - 201 Created."""
    pass