import asyncio
from pathlib import Path

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.database import run_in_worker_loop, worker_async_session
from app.models import DocumentChunk, ProjectTopic, Resource
from app.services.chunker import chunk_text
from app.services.extractor import (
    ExtractedDocument,
    crawl_urls_parallel,
    extract_pdf_pages,
    search_google_serper,
)
from app.services.nmf_pipeline import global_nmf_service, run_project_nmf
from app.workers.celery_app import celery_app

settings = get_settings()


async def _persist_and_factorize_project(
    project_id: int,
    documents: list[ExtractedDocument],
    existing_resource_id: int | None = None,
) -> dict:
    """Shared Flow 1 async helper: chunk documents, project 128D NMF vectors, & update topics."""
    async with worker_async_session() as db:
        if not documents:
            if existing_resource_id:
                res = await db.get(Resource, existing_resource_id)
                if res:
                    res.status = "FAILED"
                    await db.commit()
            return {"status": "empty", "chunks_added": 0}

        for doc in documents:
            if existing_resource_id and len(documents) == 1:
                resource = await db.get(Resource, existing_resource_id)
                if resource is None:
                    resource = Resource(
                        id=existing_resource_id,
                        project_id=project_id,
                        source_type=doc.source_type,
                        title=doc.title,
                        source_uri=doc.source_uri,
                        status="PROCESSING",
                    )
                    db.add(resource)
            else:
                resource = Resource(
                    project_id=project_id,
                    source_type=doc.source_type,
                    title=doc.title,
                    source_uri=doc.source_uri,
                    status="PROCESSING",
                )
                db.add(resource)
            await db.flush()

            chunks = chunk_text(
                doc.pages,
                chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
                overlap_ratio=settings.CHUNK_OVERLAP_RATIO,
            )
            for c in chunks:
                db.add(
                    DocumentChunk(
                        resource_id=resource.id,
                        project_id=project_id,
                        chunk_index=c.chunk_index,
                        content=c.content,
                        page_number=c.page_number,
                    )
                )
            resource.status = "READY"

        await db.flush()

        # Re-factorize all chunks in project (Global 128D + Project-level topics)
        all_chunks = list(
            (
                await db.scalars(
                    select(DocumentChunk)
                    .where(DocumentChunk.project_id == project_id)
                    .order_by(DocumentChunk.chunk_index)
                )
            ).all()
        )
        if not all_chunks:
            await db.commit()
            return {"status": "ready", "chunks_added": 0}

        texts = [c.content for c in all_chunks]
        global_nmf_service.load_if_exists()
        embeddings_128d = await asyncio.to_thread(global_nmf_service.transform_texts, texts)

        proj_nmf = await asyncio.to_thread(
            run_project_nmf,
            texts,
            settings.NMF_PROJECT_TOPICS,
            settings.NMF_TOP_KEYWORDS,
        )

        # Replace project topics with latest factorization
        await db.execute(delete(ProjectTopic).where(ProjectTopic.project_id == project_id))
        await db.flush()

        topic_id_by_index: dict[int, int] = {}
        for t in proj_nmf.topics:
            topic_row = ProjectTopic(
                project_id=project_id,
                topic_index=t.topic_index,
                top_keywords=t.top_keywords,
                weight_percentage=t.weight_percentage,
            )
            db.add(topic_row)
            await db.flush()
            topic_id_by_index[t.topic_index] = topic_row.id

        for idx, chunk_row in enumerate(all_chunks):
            dom_idx = proj_nmf.dominant_topic_indices[idx]
            chunk_row.embedding = embeddings_128d[idx].tolist()
            chunk_row.dominant_topic_id = topic_id_by_index.get(dom_idx)
            chunk_row.topic_score = proj_nmf.topic_scores[idx]

        await db.commit()
        return {
            "status": "ready",
            "total_chunks": len(all_chunks),
            "topics_discovered": len(proj_nmf.topics),
            "reconstruction_error": proj_nmf.reconstruction_error,
        }


async def _run_pdf_ingest(
    project_id: int,
    resource_id: int,
    file_path: str,
    title: str,
) -> dict:
    doc = await asyncio.to_thread(extract_pdf_pages, Path(file_path), title)
    return await _persist_and_factorize_project(
        project_id=project_id,
        documents=[doc],
        existing_resource_id=resource_id,
    )


async def _run_web_search_ingest(project_id: int, query: str, num_results: int) -> dict:
    search_items = await search_google_serper(query, num_results=num_results)
    docs = await crawl_urls_parallel(search_items) if search_items else []
    return await _persist_and_factorize_project(project_id=project_id, documents=docs)


@celery_app.task(name="ingest_pdf_task")
def ingest_pdf_task(project_id: int, resource_id: int, file_path: str, title: str) -> dict:
    """Extract PDF pages with pypdf and run Flow 1 NMF factorization asynchronously."""
    return run_in_worker_loop(
        _run_pdf_ingest(
            project_id=project_id,
            resource_id=resource_id,
            file_path=file_path,
            title=title,
        )
    )


@celery_app.task(name="ingest_web_search_task")
def ingest_web_search_task(project_id: int, query: str, num_results: int = 20) -> dict:
    """Query Serper.dev, scrape URLs concurrently with Trafilatura, and run Flow 1 NMF."""
    return run_in_worker_loop(
        _run_web_search_ingest(
            project_id=project_id,
            query=query,
            num_results=num_results,
        )
    )
