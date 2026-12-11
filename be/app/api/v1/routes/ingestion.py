from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.core.config import get_settings
from app.core.database import SessionDep
from app.models import Project, Resource
from app.schemas.research import IngestTaskResponse, WebSearchIngestRequest
from app.workers.tasks import ingest_pdf_task, ingest_web_search_task

router = APIRouter(prefix="/ingest", tags=["ingestion"])
settings = get_settings()


@router.post("/file", response_model=IngestTaskResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_pdf_file(
    project_id: Annotated[int, Form()],
    file: Annotated[UploadFile, File()],
    db: SessionDep,
) -> IngestTaskResponse:
    """Upload a PDF document and enqueue Flow 1 NMF ingestion task in Celery."""
    project = await db.get(Project, project_id)
    if not project or project.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Project not found")

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are supported initially")

    resource = Resource(
        project_id=project_id,
        source_type="FILE",
        title=file.filename,
        source_uri="",
        status="PROCESSING",
    )
    db.add(resource)
    await db.flush()

    upload_dir = Path(settings.UPLOAD_DIR) / str(project_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest_path = upload_dir / f"{resource.id}_{file.filename}"
    dest_path.write_bytes(await file.read())

    resource.source_uri = str(dest_path)
    await db.commit()

    task = ingest_pdf_task.delay(
        project_id=project_id,
        resource_id=resource.id,
        file_path=str(dest_path),
        title=file.filename,
    )
    return IngestTaskResponse(
        task_id=task.id,
        project_id=project_id,
        status="PROCESSING",
        message=f"Queued PDF ingestion for {file.filename}",
    )


@router.post("/web-search", response_model=IngestTaskResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_web_search(
    payload: WebSearchIngestRequest,
    db: SessionDep,
) -> IngestTaskResponse:
    """Trigger Google Search (Serper.dev) + Trafilatura + NMF ingestion in Celery."""
    project = await db.get(Project, payload.project_id)
    if not project or project.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Project not found")

    task = ingest_web_search_task.delay(
        project_id=payload.project_id,
        query=payload.query,
        num_results=payload.num_results,
    )
    return IngestTaskResponse(
        task_id=task.id,
        project_id=payload.project_id,
        status="PROCESSING",
        message=f"Queued web search ingestion for '{payload.query}'",
    )
