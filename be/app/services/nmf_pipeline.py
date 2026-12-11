from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
from numpy.typing import NDArray
from scipy.sparse import csr_matrix
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

from app.core.config import get_settings

settings = get_settings()


@dataclass(slots=True)
class TopicSummary:
    """Topic extracted from Project-level NMF matrix H and W."""

    topic_index: int
    top_keywords: list[str]
    weight_percentage: float


@dataclass(slots=True)
class ProjectNmfResult:
    """Project-level NMF assignment for each chunk and discovered topics."""

    topics: list[TopicSummary]
    dominant_topic_indices: list[int]
    topic_scores: list[float]
    reconstruction_error: float


class GlobalNmfService:
    """Manages Global pre-fitted TF-IDF (d=10,000) and Global NMF (k=128) models."""

    def __init__(self, model_dir: Path | None = None) -> None:
        self.model_dir = model_dir or settings.NMF_MODEL_DIR
        self.vectorizer_path = self.model_dir / "tfidf_global.joblib"
        self.nmf_path = self.model_dir / "nmf_global.joblib"
        self.vectorizer: TfidfVectorizer | None = None
        self.nmf_model: NMF | None = None

    @property
    def is_ready(self) -> bool:
        return self.vectorizer is not None and self.nmf_model is not None

    def load_if_exists(self) -> bool:
        """Load pre-fitted .joblib artifacts into RAM if available."""
        if self.vectorizer_path.exists() and self.nmf_path.exists():
            self.vectorizer = joblib.load(self.vectorizer_path)
            self.nmf_model = joblib.load(self.nmf_path)
            return True
        return False

    def fit_and_save(
        self,
        corpus: list[str],
        max_features: int | None = None,
        n_components: int | None = None,
    ) -> None:
        """Fit Global TF-IDF + NMF (init='nndsvda') on background scientific corpus."""
        if not corpus:
            raise ValueError("Cannot fit Global NMF on an empty corpus.")

        max_feat = max_features or settings.TFIDF_MAX_FEATURES
        k_global = min(n_components or settings.NMF_GLOBAL_COMPONENTS, len(corpus))

        vectorizer = TfidfVectorizer(
            max_features=max_feat,
            ngram_range=(1, 2),
            stop_words="english",
            lowercase=True,
        )
        tfidf_matrix: csr_matrix = vectorizer.fit_transform(corpus)

        # nndsvda requires n_components <= min(n_samples, n_features)
        effective_k = max(1, min(k_global, tfidf_matrix.shape[0], tfidf_matrix.shape[1]))
        init_method = "nndsvda" if effective_k <= min(tfidf_matrix.shape) else "random"

        nmf = NMF(
            n_components=effective_k,
            init=init_method,
            random_state=42,
            max_iter=300,
        )
        nmf.fit(tfidf_matrix)

        self.model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(vectorizer, self.vectorizer_path)
        joblib.dump(nmf, self.nmf_path)
        self.vectorizer = vectorizer
        self.nmf_model = nmf

    def transform_texts(self, texts: list[str]) -> NDArray[np.float64]:
        """Project texts into the fixed Global NMF 128D nonnegative topic space."""
        if not self.is_ready:
            # Bootstrap dynamically on current batch if no pre-fitted .joblib exists yet
            self.fit_and_save(texts)

        assert self.vectorizer is not None and self.nmf_model is not None
        tfidf_vec = self.vectorizer.transform(texts)
        w_matrix: NDArray[np.float64] = self.nmf_model.transform(tfidf_vec)

        # Pad to NMF_GLOBAL_COMPONENTS if bootstrapped on a tiny corpus (< 128 chunks)
        target_dim = settings.NMF_GLOBAL_COMPONENTS
        if w_matrix.shape[1] < target_dim:
            pad_width = target_dim - w_matrix.shape[1]
            w_matrix = np.pad(w_matrix, ((0, 0), (0, pad_width)), mode="constant")
        return w_matrix[:, :target_dim]


def run_project_nmf(
    chunks: list[str],
    n_topics: int | None = None,
    top_n_keywords: int | None = None,
) -> ProjectNmfResult:
    """Run Project-level NMF (k_topic = 5..8) to extract topic keywords (H) & weights (W)."""
    if not chunks:
        raise ValueError("Chunks list cannot be empty for project-level NMF.")

    k_requested = n_topics or settings.NMF_PROJECT_TOPICS
    n_keywords = top_n_keywords or settings.NMF_TOP_KEYWORDS

    vectorizer = TfidfVectorizer(
        max_features=settings.TFIDF_MAX_FEATURES,
        ngram_range=(1, 2),
        stop_words="english",
        lowercase=True,
    )
    v_matrix = vectorizer.fit_transform(chunks)
    feature_names = vectorizer.get_feature_names_out()

    k_effective = max(1, min(k_requested, v_matrix.shape[0], v_matrix.shape[1]))
    init_method = "nndsvda" if k_effective <= min(v_matrix.shape) else "random"

    nmf = NMF(
        n_components=k_effective,
        init=init_method,
        random_state=42,
        max_iter=300,
    )
    w_matrix = nmf.fit_transform(v_matrix)
    h_matrix = nmf.components_

    total_weight = float(w_matrix.sum()) or 1.0
    topics: list[TopicSummary] = []
    for topic_idx in range(k_effective):
        top_indices = h_matrix[topic_idx].argsort()[::-1][:n_keywords]
        keywords = [str(feature_names[idx]) for idx in top_indices]
        topic_weight = float(w_matrix[:, topic_idx].sum()) / total_weight * 100.0
        topics.append(
            TopicSummary(
                topic_index=topic_idx,
                top_keywords=keywords,
                weight_percentage=round(topic_weight, 2),
            )
        )

    dominant_indices = [int(row.argmax()) for row in w_matrix]
    scores = [float(row.max()) for row in w_matrix]

    return ProjectNmfResult(
        topics=topics,
        dominant_topic_indices=dominant_indices,
        topic_scores=scores,
        reconstruction_error=float(nmf.reconstruction_err_),
    )


def diversify_chunks_by_topic(
    candidates: list[dict],
    top_k: int = 6,
) -> list[dict]:
    """Select top-k chunks round-robin across dominant_topic_id to avoid redundant context."""
    if len(candidates) <= top_k:
        return candidates

    buckets: dict[int | None, list[dict]] = {}
    for item in candidates:
        topic_id = item.get("dominant_topic_id")
        buckets.setdefault(topic_id, []).append(item)

    selected: list[dict] = []
    selected_ids: set[str] = set()
    topic_keys = list(buckets.keys())
    depth = 0

    while len(selected) < top_k:
        progressed = False
        for key in topic_keys:
            bucket = buckets[key]
            if depth < len(bucket):
                candidate = bucket[depth]
                cid = str(candidate["chunk_id"])
                if cid not in selected_ids:
                    selected.append(candidate)
                    selected_ids.add(cid)
                    progressed = True
                if len(selected) >= top_k:
                    break
        if not progressed:
            break
        depth += 1

    return selected


global_nmf_service = GlobalNmfService()
