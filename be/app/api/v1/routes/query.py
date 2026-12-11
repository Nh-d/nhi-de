from fastapi import APIRouter, HTTPException
from sse_starlette.sse import EventSourceResponse

from app.core.database import SessionDep
from app.models import Project
from app.schemas.research import QueryRequest
from app.services.query_engine import retrieve_relevant_chunks, stream_research_answer

router = APIRouter(prefix="/query", tags=["query"])


@router.post("/stream")
async def query_research_stream(
    payload: QueryRequest,
    db: SessionDep,
) -> EventSourceResponse:
    """Flow 2: Topic-guided NMF vector retrieval + SSE streamed LLM synthesis."""
    project = await db.get(Project, payload.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    chunks, retrieval_mode = await retrieve_relevant_chunks(
        db=db,
        project_id=payload.project_id,
        question=payload.question,
    )
    return EventSourceResponse(
        stream_research_answer(
            question=payload.question,
            chunks=chunks,
            retrieval_mode=retrieval_mode,
        )
    )
