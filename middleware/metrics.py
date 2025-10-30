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
            
            message = getattr(request.state, 'log_message', None)
            if not message:
                if response.status_code >= 500:
                    message = "API request failed - server error"
                elif response.status_code >= 400:
                    message = "API request failed - client error"
                else:
                    message = "API request completed"
            
            # Determine log level based on status code
            if response.status_code >= 500:
                log_level = "error"
            elif response.status_code >= 400:
                log_level = "warning"
            else:
                log_level = "info"
            
            # Log with appropriate level
            getattr(logger, log_level)(
                message,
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
            
            message = getattr(request.state, 'log_message', f"API request failed - Unhandled exception: {str(e)}")
            
            logger.error(
                message,
                extra={
                    "method": method.upper(),
                    "path": request.url.path,
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "duration_ms": round(duration_ms, 2)
                },
                exc_info=True
            )
            raise