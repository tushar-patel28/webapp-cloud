from datetime import datetime
from pydantic import BaseModel, Field

class ImageResponse(BaseModel):
    """Response model for image information."""
    
    image_id: int = Field(..., description="Image ID")
    product_id: int = Field(..., description="Product ID")
    file_name: str = Field(..., description="Image file name")
    date_created: datetime = Field(..., description="Image upload timestamp")
    s3_bucket_path: str = Field(..., description="S3 bucket path")

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "image_id": 1,
                "product_id": 1,
                "file_name": "product-image.jpg",
                "date_created": "2016-08-29T09:12:33.001Z",
                "s3_bucket_path": "s3://bucket-name/products/1/image_1.jpg"
            }
        }