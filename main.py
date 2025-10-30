import logging
import sys
import json
from datetime import datetime
from pathlib import Path
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from statsd import StatsClient

from database import create_tables, settings
from routers.health import router as health_router
from routers.user import router as user_router
from routers.product import router as product_router
from routers.image import router as image_router
from core.exceptions import ServiceUnavailableError
from middleware.metrics import MetricsMiddleware

# Configure logging
def setup_logging():
    """Configure logging to both file and console with JSON formatting."""
    
    class JsonFormatter(logging.Formatter):
        """Custom JSON formatter for structured logging."""
        
        def format(self, record):
            log_data = {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            
            # Add exception info if present
            if record.exc_info:
                log_data["exception"] = self.formatException(record.exc_info)
            
            # Add any extra fields passed via extra={}
            for key, value in record.__dict__.items():
                if key not in ['name', 'msg', 'args', 'created', 'filename', 'funcName',
                              'levelname', 'levelno', 'lineno', 'module', 'msecs',
                              'message', 'pathname', 'process', 'processName',
                              'relativeCreated', 'thread', 'threadName', 'exc_info',
                              'exc_text', 'stack_info', 'taskName']:
                    log_data[key] = value
            
            return json.dumps(log_data)
    
    # Set up root logger
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # JSON formatter
    json_formatter = JsonFormatter()
    
    # Console handler (always works)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(json_formatter)
    logger.addHandler(console_handler)
    
    # File handler - only in production (CloudWatch picks it up)
    try:
        log_dir = Path("/var/log/csye6225")
        if log_dir.exists() or log_dir.parent.exists():
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(
                log_dir / "webapp.log",
                mode='a',
                encoding='utf-8'
            )
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(json_formatter)
            logger.addHandler(file_handler)
            logger.info("File logging enabled", extra={"log_file": str(log_dir / "webapp.log")})
    except Exception as e:
        # Log directory doesn't exist (CI environment) - console only
        logger.info(f"File logging unavailable (console only): {e}")
    
    return logger

logger = setup_logging()

# Initialize StatsD client for CloudWatch metrics
# In CI/local: StatsD server may not exist, but client won't fail until metrics are sent
# We'll catch those errors gracefully in middleware
try:
    statsd_client = StatsClient(host='localhost', port=8125, prefix='webapp')
    logger.info("StatsD client initialized")
except Exception as e:
    logger.warning(f"StatsD client initialization failed (metrics disabled): {e}")
    # Create a dummy client that does nothing
    class DummyStatsClient:
        def incr(self, *args, **kwargs): pass
        def timing(self, *args, **kwargs): pass
        def gauge(self, *args, **kwargs): pass
    statsd_client = DummyStatsClient()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    try:
        logger.info("=" * 50)
        logger.info("Application starting up...")
        logger.info(f"Database: {settings.db_host}:{settings.db_port}/{settings.db_name}")
        logger.info(f"S3 Bucket: {settings.s3_bucket_name}")
        logger.info(f"AWS Region: {settings.aws_region}")
        
        await create_tables()
        logger.info("Database tables initialized successfully")
        logger.info("Application startup complete")
        logger.info("=" * 50)
        
    except Exception as e:
        logger.error(f"Application startup failed: {str(e)}", exc_info=True)
        statsd_client.incr("app.startup.error")
    
    yield
    
    logger.info("Application shutting down...")
    logger.info("Application shutdown complete")

app = FastAPI(
    title="CSYE6225 Web Application",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)

# Add metrics middleware
app.add_middleware(MetricsMiddleware, statsd_client=statsd_client)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    """Handle request validation errors (422 -> 400)."""
    logger.warning(
        "Validation error",
        extra={
            "method": request.method,
            "path": str(request.url.path),
            "errors": exc.errors()
        }
    )
    if exc.errors():
        error_msg = exc.errors()[0].get('msg', 'Invalid input')
        return JSONResponse(status_code=400, content={"detail": error_msg})
    return JSONResponse(status_code=400, content={"detail": "Invalid input data"})

@app.exception_handler(ValidationError)
async def pydantic_validation_exception_handler(request, exc):
    """Handle Pydantic validation errors."""
    logger.warning(
        "Pydantic validation error",
        extra={
            "method": request.method,
            "path": str(request.url.path)
        }
    )
    return JSONResponse(status_code=400, content={"detail": "Bad Request"})

@app.exception_handler(ServiceUnavailableError)
async def service_unavailable_handler(request, exc):
    """Handle 503 Service Unavailable errors."""
    logger.error(
        "Service unavailable",
        extra={
            "method": request.method,
            "path": str(request.url.path),
            "error": str(exc)
        }
    )
    statsd_client.incr("app.service_unavailable")
    return JSONResponse(status_code=503, content={"detail": "Service Unavailable"})

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle unexpected exceptions."""
    logger.error(
        "Unhandled exception",
        extra={
            "method": request.method,
            "path": str(request.url.path),
            "error": str(exc)
        },
        exc_info=True
    )
    statsd_client.incr("app.error.unhandled")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

# Include routers
app.include_router(health_router)
app.include_router(user_router)
app.include_router(product_router)
app.include_router(image_router)

# Store statsd client in app state for routers to access
app.state.statsd = statsd_client

if __name__ == "__main__":
    logger.info(f"Starting Uvicorn server on {settings.host}:{settings.port}")
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        log_config=None  # Disable uvicorn's default logging config
    )