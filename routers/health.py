import logging
import time
from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy import insert
from database import SessionLocal
from models import HealthCheck

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "X-Content-Type-Options": "nosniff",
}

@router.get("/healthz")
async def health_check(request: Request) -> Response:
    """Health check endpoint with database connectivity test."""
    # Get StatsD client from app state
    statsd = request.app.state.statsd
    
    # 400 if GET has any payload or query params
    body = await request.body()
    if body or request.query_params:
        logger.warning("Health check called with payload or query params")
        return Response(status_code=400, headers=CACHE_HEADERS)
    
    try:
        # Track DB query time
        start_time = time.time()
        
        async with SessionLocal() as session:
            await session.execute(insert(HealthCheck).values({}))
            await session.commit()
        
        # Record DB query duration
        duration_ms = (time.time() - start_time) * 1000
        statsd.timing("db.healthcheck.duration", duration_ms)
        
        logger.info(f"Health check passed - DB query: {duration_ms:.2f}ms")
        return Response(status_code=200, headers=CACHE_HEADERS)
     
    except Exception as e:
        statsd.incr("db.healthcheck.error")
        logger.error(f"Health check failed - DB error: {str(e)}", exc_info=True)
        return Response(status_code=503, headers=CACHE_HEADERS)

@router.post("/healthz")
@router.put("/healthz")
@router.patch("/healthz")
@router.delete("/healthz")
@router.options("/healthz")
async def health_check_not_allowed():
    """Explicit 405 for non-GET methods."""
    return Response(status_code=405, headers={**CACHE_HEADERS, "Allow": "GET"})