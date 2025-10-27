import os
import sys
import uvicorn

# Required environment variables
REQUIRED_ENV_VARS = [
    "DB_HOST",
    "DB_PORT", 
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD"
]

# Check all required variables are set
missing_vars = [var for var in REQUIRED_ENV_VARS if var not in os.environ]
if missing_vars:
    print(f"ERROR: Missing required environment variables: {', '.join(missing_vars)}")
    print("Please set them in CI secrets or your .env file")
    sys.exit(1)

# Set S3 defaults only (not sensitive)
if "S3_BUCKET_NAME" not in os.environ:
    os.environ["S3_BUCKET_NAME"] = "test-bucket"
if "AWS_REGION" not in os.environ:
    os.environ["AWS_REGION"] = "us-east-1"

# Now import and run the app
from main import app
from database import settings

if __name__ == "__main__":
    print(f"Starting test server with database: {settings.database_url}")
    print(f"S3 Bucket: {settings.s3_bucket_name}")
    print(f"Server running on: http://{settings.host}:{settings.port}")
    print("=" * 60)
    uvicorn.run(app, host=settings.host, port=settings.port, log_config=None)