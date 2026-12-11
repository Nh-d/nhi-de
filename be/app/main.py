from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router
from app.core.config import get_settings
from app.core.database import async_engine
from app.services.nmf_pipeline import global_nmf_service

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Load pre-fitted Global NMF artifacts into RAM and dispose DB pool on shutdown."""
    global_nmf_service.load_if_exists()
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    settings.NMF_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    try:
        yield
    finally:
        await async_engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
