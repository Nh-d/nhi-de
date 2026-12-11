from pathlib import Path

import numpy as np

from app.services.chunker import chunk_text
from app.services.nmf_pipeline import (
    GlobalNmfService,
    diversify_chunks_by_topic,
    run_project_nmf,
)


def test_chunk_text_with_overlap() -> None:
    words = [f"word{i}" for i in range(120)]
    chunks = chunk_text([(1, " ".join(words))], chunk_size_tokens=50, overlap_ratio=0.2)
    assert len(chunks) >= 3
    assert chunks[0].page_number == 1
    assert chunks[0].chunk_index == 0


def test_global_and_project_nmf_nonnegative(tmp_path: Path) -> None:
    corpus = [
        "nonnegative matrix factorization topic modeling sparse tfidf vectors",
        "retrieval augmented generation vector database cosine similarity search",
        "fastapi asynchronous python backend celery redis worker queue",
        "scientific literature synthesis large language models citations",
        "pgvector postgresql embedding index approximate nearest neighbor",
        "web crawling trafilatura pdf extraction pymupdf semantic chunking",
    ]
    global_service = GlobalNmfService(model_dir=tmp_path)
    global_service.fit_and_save(corpus, max_features=200, n_components=4)
    assert global_service.is_ready

    embeddings = global_service.transform_texts(corpus)
    assert embeddings.shape == (len(corpus), 128)
    assert np.all(embeddings >= 0.0)

    proj_result = run_project_nmf(corpus, n_topics=3, top_n_keywords=4)
    assert len(proj_result.topics) == 3
    assert len(proj_result.dominant_topic_indices) == len(corpus)
    assert all(len(t.top_keywords) == 4 for t in proj_result.topics)


def test_diversify_chunks_by_topic() -> None:
    candidates = [
        {"chunk_id": "1", "dominant_topic_id": 10},
        {"chunk_id": "2", "dominant_topic_id": 10},
        {"chunk_id": "3", "dominant_topic_id": 10},
        {"chunk_id": "4", "dominant_topic_id": 20},
        {"chunk_id": "5", "dominant_topic_id": 30},
        {"chunk_id": "6", "dominant_topic_id": 20},
        {"chunk_id": "7", "dominant_topic_id": 30},
    ]
    selected = diversify_chunks_by_topic(candidates, top_k=6)
    assert len(selected) == 6
    topic_ids = [item["dominant_topic_id"] for item in selected[:3]]
    assert set(topic_ids) == {10, 20, 30}
