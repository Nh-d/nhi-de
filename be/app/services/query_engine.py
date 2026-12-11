import json
from collections.abc import AsyncGenerator

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.services.nmf_pipeline import diversify_chunks_by_topic, global_nmf_service

settings = get_settings()


async def retrieve_relevant_chunks(
    db: AsyncSession,
    project_id: int,
    question: str,
) -> tuple[list[dict], str]:
    """
    Flow 2 retrieval:
    1. Project question via Global NMF -> q_nmf (128D).
    2. If ||q_nmf||_2 == 0 (OOV cold-start), fall back to PostgreSQL Full-Text Search.
    3. Otherwise run pgvector cosine similarity Top-20, then topic-diversify to Top-6.
    """
    retrieval_mode = "nmf_pgvector"
    q_vec = global_nmf_service.transform_texts([question])[0]
    norm = float(np.linalg.norm(q_vec))

    if norm == 0.0:
        retrieval_mode = "fts_fallback"
        rows = await _full_text_fallback(db, project_id, question, limit=settings.TOP_K_VECTOR_SEARCH)
    else:
        rows = await _pgvector_cosine_search(
            db, project_id, q_vec.tolist(), limit=settings.TOP_K_VECTOR_SEARCH
        )
        if not rows:
            retrieval_mode = "fts_fallback"
            rows = await _full_text_fallback(
                db, project_id, question, limit=settings.TOP_K_VECTOR_SEARCH
            )

    diversified = diversify_chunks_by_topic(rows, top_k=settings.TOP_K_DIVERSIFIED)
    return diversified, retrieval_mode


async def _pgvector_cosine_search(
    db: AsyncSession,
    project_id: int,
    q_vec: list[float],
    limit: int,
) -> list[dict]:
    vec_literal = "[" + ",".join(f"{val:.6f}" for val in q_vec) + "]"
    sql = text(
        """
        SELECT
            dc.id AS chunk_id,
            dc.resource_id,
            r.title,
            r.source_uri,
            dc.page_number,
            dc.dominant_topic_id,
            pt.top_keywords,
            dc.content,
            1 - (dc.embedding <=> CAST(:q_vec AS vector)) AS similarity
        FROM document_chunks dc
        JOIN resources r ON r.id = dc.resource_id
        LEFT JOIN project_topics pt ON pt.id = dc.dominant_topic_id
        WHERE dc.project_id = :project_id
          AND dc.embedding IS NOT NULL
        ORDER BY dc.embedding <=> CAST(:q_vec AS vector) ASC
        LIMIT :limit
        """
    )
    result = await db.execute(
        sql,
        {"q_vec": vec_literal, "project_id": project_id, "limit": limit},
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def _full_text_fallback(
    db: AsyncSession,
    project_id: int,
    question: str,
    limit: int,
) -> list[dict]:
    sql = text(
        """
        SELECT
            dc.id AS chunk_id,
            dc.resource_id,
            r.title,
            r.source_uri,
            dc.page_number,
            dc.dominant_topic_id,
            pt.top_keywords,
            dc.content,
            ts_rank(dc.content_tsv, plainto_tsquery('simple', :query)) AS similarity
        FROM document_chunks dc
        JOIN resources r ON r.id = dc.resource_id
        LEFT JOIN project_topics pt ON pt.id = dc.dominant_topic_id
        WHERE dc.project_id = :project_id
        ORDER BY similarity DESC, dc.chunk_index ASC
        LIMIT :limit
        """
    )
    result = await db.execute(
        sql,
        {"query": question, "project_id": project_id, "limit": limit},
    )
    return [dict(row._mapping) for row in result.fetchall()]


def _build_synthesis_prompt(question: str, chunks: list[dict]) -> str:
    context_blocks = []
    for idx, chunk in enumerate(chunks, start=1):
        keywords = ", ".join(chunk.get("top_keywords") or [])
        page_info = f" (p.{chunk['page_number']})" if chunk.get("page_number") else ""
        context_blocks.append(
            f"[{idx}] Source: {chunk['title']}{page_info} | URI: {chunk['source_uri']}\n"
            f"Topic Keywords: {keywords or 'N/A'}\n"
            f"Excerpt: {chunk['content']}"
        )
    joined_context = "\n\n".join(context_blocks)
    return (
        "Bạn là trợ lý nghiên cứu khoa học Nhị Đệ. Hãy tổng hợp câu trả lời có cấu trúc rõ ràng, "
        "chính xác theo các nguồn bên dưới và gắn trích dẫn [1], [2]... tương ứng.\n\n"
        f"Câu hỏi nghiên cứu: {question}\n\n"
        f"Tài liệu tham khảo (đã đa dạng hóa theo chủ đề NMF):\n{joined_context}"
    )


async def stream_research_answer(
    question: str,
    chunks: list[dict],
    retrieval_mode: str,
) -> AsyncGenerator[dict[str, str]]:
    """Yield SSE events: metadata/citations first, then streamed tokens, then done."""
    citations = [
        {
            "citation_index": idx,
            "chunk_id": int(c["chunk_id"]),
            "resource_id": int(c["resource_id"]),
            "title": c["title"],
            "source_uri": c["source_uri"],
            "page_number": c.get("page_number"),
            "dominant_topic_id": c.get("dominant_topic_id"),
            "topic_keywords": c.get("top_keywords") or [],
            "similarity": float(c.get("similarity") or 0.0),
            "excerpt": c["content"][:320],
        }
        for idx, c in enumerate(chunks, start=1)
    ]

    yield {
        "event": "metadata",
        "data": json.dumps({"retrieval_mode": retrieval_mode, "citations": citations}),
    }

    if not chunks:
        yield {
            "event": "token",
            "data": json.dumps(
                {
                    "text": (
                        "Chưa có dữ liệu chunk nào trong project này. "
                        "Hãy upload PDF hoặc thu thập tài liệu từ Google Search trước."
                    )
                }
            ),
        }
        yield {"event": "done", "data": json.dumps({"status": "completed"})}
        return

    prompt = _build_synthesis_prompt(question, chunks)

    # Stream from Gemini / OpenAI when API key is configured; otherwise synthesize structured preview
    if settings.LLM_PROVIDER == "gemini" and settings.GEMINI_API_KEY:
        from google import genai

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content_stream(
            model=settings.GEMINI_MODEL,
            contents=prompt,
        )
        for chunk in response:
            if chunk.text:
                yield {"event": "token", "data": json.dumps({"text": chunk.text})}
    elif settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        stream = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            stream=True,
        )
        async for event in stream:
            delta = event.choices[0].delta.content
            if delta:
                yield {"event": "token", "data": json.dumps({"text": delta})}
    else:
        summary_lines = [
            f"### Tổng hợp nghiên cứu ({retrieval_mode})\n\n",
            f"**Câu hỏi:** {question}\n\n",
            "Chưa cấu hình `GEMINI_API_KEY` hoặc `OPENAI_API_KEY` trong `.env`. "
            "Dưới đây là các đoạn trích dẫn đa dạng chủ đề NMF được truy xuất:\n\n",
        ]
        for idx, c in enumerate(chunks, start=1):
            summary_lines.append(f"- **[{idx}] {c['title']}**: {c['content'][:220]}...\n")
        for line in summary_lines:
            yield {"event": "token", "data": json.dumps({"text": line})}

    yield {"event": "done", "data": json.dumps({"status": "completed"})}
