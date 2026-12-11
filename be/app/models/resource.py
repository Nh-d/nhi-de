from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.document_chunk import DocumentChunk
    from app.models.project import Project


class Resource(Base):
    """Uploaded file or Google Search crawled web resource."""

    __tablename__ = "resources"
    __table_args__ = (
        CheckConstraint("source_type IN ('FILE', 'WEB_SEARCH')", name="ck_resources_source_type"),
        Index("idx_resources_project", "project_id"),
    )

    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)  # FILE | WEB_SEARCH
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_uri: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PROCESSING", server_default="PROCESSING")

    project: Mapped["Project"] = relationship(back_populates="resources")
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="resource", cascade="all, delete-orphan"
    )
