import logging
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

# GET /healthz — empty body responses only
@router.get("/healthz")
async def health_check(request: Request) -> Response:
    # 400 if GET has any payload
    body = await request.body()
    if body:
        return Response(status_code=400, headers=CACHE_HEADERS)
    
    if request.query_params:
        return Response(status_code=400, headers=CACHE_HEADERS)
    
    try:
        async with SessionLocal() as session:
            await session.execute(insert(HealthCheck).values({}))
            await session.commit()
        return Response(status_code=200, headers=CACHE_HEADERS)  
     
    except Exception as e:
        logger.error(f"/healthz insert failed: {e}")
        return Response(status_code=503, headers=CACHE_HEADERS)

# Explicit 405 for non-GET with Allow header
@router.post("/healthz")
@router.put("/healthz")
@router.patch("/healthz")
@router.delete("/healthz")
@router.options("/healthz")
async def health_check_not_allowed():
    return Response(status_code=405, headers={**CACHE_HEADERS, "Allow": "GET"})