from fastapi import APIRouter

from .routes import health, ingestion, projects, query

router = APIRouter(prefix="/v1")

router.include_router(health.router)
router.include_router(ingestion.router)
router.include_router(projects.router)
router.include_router(query.router)
