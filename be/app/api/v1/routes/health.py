from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.research import HealthResponse
from app.services.nmf_pipeline import global_nmf_service

router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Service liveness and Global NMF readiness probe."""
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        nmf_global_ready=global_nmf_service.is_ready,
    )
