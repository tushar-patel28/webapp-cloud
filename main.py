import logging
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from database import create_tables, settings
from routers.health import router as health_router
from routers.user import router as user_router
from routers.product import router as product_router
from routers.image import router as image_router
from core.exceptions import ServiceUnavailableError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await create_tables()
        logger.info("Startup complete.")
    except Exception as e:
        logger.error(f"Startup DB init skipped due to error: {e}")
    yield
    logger.info("Shutdown complete.")

app = FastAPI(
    title="Health Check API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    """Convert 422 validation errors to 400 Bad Request with original messages"""
    # Get the first error message
    if exc.errors():
        error_msg = exc.errors()[0].get('msg', 'Invalid input')
        return JSONResponse(
            status_code=400,
            content={"detail": error_msg}
        )
    
    return JSONResponse(
        status_code=400,
        content={"detail": "Invalid input data"}
    )

@app.exception_handler(ValidationError)
async def pydantic_validation_exception_handler(request, exc):
    """Convert Pydantic validation errors to 400 Bad Request"""
    return JSONResponse(
        status_code=400,
        content={"detail": "Bad Request"}
    )

@app.exception_handler(ServiceUnavailableError)
async def service_unavailable_handler(request, exc):
    """Handle 503 Service Unavailable errors"""
    return JSONResponse(
        status_code=503,
        content={"detail": "Service Unavailable"}
    )

# Include routers
app.include_router(health_router)
app.include_router(user_router)
app.include_router(product_router)
app.include_router(image_router)

if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.host, port=settings.port)