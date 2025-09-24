import logging
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from database import create_tables, settings
from routers.health import router as health_router
from routers.user import router as user_router
from routers.product import router as product_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Don't crash app if DB is down; let /healthz report 503 instead.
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

# Include routers
app.include_router(health_router)
app.include_router(user_router)
app.include_router(product_router)

if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.host, port=settings.port)