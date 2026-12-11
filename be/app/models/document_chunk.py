from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import Computed, Float, ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.resource import Resource

settings = get_settings()


class DocumentChunk(Base):
    """Semantic chunk with 128D NMF topic embedding stored in pgvector."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        Index("idx_chunks_project", "project_id"),
        Index("idx_chunks_tsv", "content_tsv", postgresql_using="gin"),
        Index(
            "idx_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    resource_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dominant_topic_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("project_topics.id", ondelete="SET NULL"), nullable=True
    )
    topic_score: Mapped[float] = mapped_column(Float, default=0.0, server_default="0.0")
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.NMF_GLOBAL_COMPONENTS), nullable=True
    )
    content_tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('simple', content)", persisted=True),
        nullable=False,
    )

    resource: Mapped["Resource"] = relationship(back_populates="chunks")
