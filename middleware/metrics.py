import time
import logging
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from statsd import StatsClient

logger = logging.getLogger(__name__)

class MetricsMiddleware(BaseHTTPMiddleware):
    """Middleware to track API call counts and response times."""
    
    # Paths to ignore in logs (noise from bots/browsers)
    IGNORED_PATHS = {
        '/',
        '/favicon.ico',
        '/robots.txt',
        '/apple-touch-icon.png',
        '/apple-touch-icon-precomposed.png',
    }
    
    def __init__(self, app, statsd_client: StatsClient):
        super().__init__(app)
        self.statsd = statsd_client
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip logging for ignored paths
        if request.url.path in self.IGNORED_PATHS:
            return await call_next(request)
        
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
            
            # Log request with structured fields
            logger.info(
                "API request completed",
                extra={
                    "method": method.upper(),
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2)
                }
            )
            
            return response
            
        except Exception as e:
            # Record error and duration
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.incr(f"{metric_name}.error")
            self.statsd.timing(f"{metric_name}.duration", duration_ms)
            
            logger.error(
                "API request failed",
                extra={
                    "method": method.upper(),
                    "path": request.url.path,
                    "error": str(e),
                    "duration_ms": round(duration_ms, 2)
                },
                exc_info=True
            )
            raise