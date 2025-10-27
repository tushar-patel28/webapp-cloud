import time
import logging
from typing import BinaryIO
from statsd import StatsClient
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

class S3ClientWithMetrics:
    """S3 client wrapper that tracks operation times."""
    
    def __init__(self, statsd_client: StatsClient, bucket_name: str, region: str):
        self.statsd = statsd_client
        self.bucket_name = bucket_name
        self.s3_client = boto3.client('s3', region_name=region)
    
    def upload_file(self, file_obj: BinaryIO, key: str, content_type: str) -> str:
        """Upload file to S3 with metrics tracking."""
        start_time = time.time()
        
        try:
            self.s3_client.upload_fileobj(
                file_obj,
                self.bucket_name,
                key,
                ExtraArgs={'ContentType': content_type}
            )
            
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.timing("s3.upload.duration", duration_ms)
            self.statsd.incr("s3.upload.success")
            
            logger.info(f"S3 Upload: {key} - {duration_ms:.2f}ms")
            
            return f"https://{self.bucket_name}.s3.amazonaws.com/{key}"
            
        except ClientError as e:
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.incr("s3.upload.error")
            self.statsd.timing("s3.upload.duration", duration_ms)
            
            logger.error(
                f"S3 Upload failed for {key}: {str(e)} - {duration_ms:.2f}ms",
                exc_info=True
            )
            raise
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.incr("s3.upload.error")
            self.statsd.timing("s3.upload.duration", duration_ms)
            
            logger.error(
                f"S3 Upload unexpected error for {key}: {str(e)} - {duration_ms:.2f}ms",
                exc_info=True
            )
            raise
    
    def delete_file(self, key: str) -> None:
        """Delete file from S3 with metrics tracking."""
        start_time = time.time()
        
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=key
            )
            
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.timing("s3.delete.duration", duration_ms)
            self.statsd.incr("s3.delete.success")
            
            logger.info(f"S3 Delete: {key} - {duration_ms:.2f}ms")
            
        except ClientError as e:
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.incr("s3.delete.error")
            self.statsd.timing("s3.delete.duration", duration_ms)
            
            logger.error(
                f"S3 Delete failed for {key}: {str(e)} - {duration_ms:.2f}ms",
                exc_info=True
            )
            raise
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.incr("s3.delete.error")
            self.statsd.timing("s3.delete.duration", duration_ms)
            
            logger.error(
                f"S3 Delete unexpected error for {key}: {str(e)} - {duration_ms:.2f}ms",
                exc_info=True
            )
            raise