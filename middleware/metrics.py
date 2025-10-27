import time
import logging
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from statsd import StatsClient

logger = logging.getLogger(__name__)

class MetricsMiddleware(BaseHTTPMiddleware):
    """Middleware to track API call counts and response times."""
    
    def __init__(self, app, statsd_client: StatsClient):
        super().__init__(app)
        self.statsd = statsd_client
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Start timer
        start_time = time.time()
        
        # Get endpoint path for metric naming
        endpoint = request.url.path.replace('/', '.').strip('.')
        if not endpoint:
            endpoint = "root"
        
        method = request.method.lower()
        metric_name = f"api.{method}.{endpoint}"
        
        # Increment API call counter
        self.statsd.incr(f"{metric_name}.count")
        
        try:
            # Process request
            response = await call_next(request)
            
            # Record API response time
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.timing(f"{metric_name}.duration", duration_ms)
            
            # Log request with status
            logger.info(
                f"{method.upper()} {request.url.path} - "
                f"Status: {response.status_code} - "
                f"Duration: {duration_ms:.2f}ms"
            )
            
            return response
            
        except Exception as e:
            # Record error and duration
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.incr(f"{metric_name}.error")
            self.statsd.timing(f"{metric_name}.duration", duration_ms)
            
            logger.error(
                f"{method.upper()} {request.url.path} - "
                f"Error: {str(e)} - "
                f"Duration: {duration_ms:.2f}ms",
                exc_info=True
            )
            raise