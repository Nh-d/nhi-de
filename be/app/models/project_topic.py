from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.project import Project


class ProjectTopic(Base):
    """Latent topic discovered by Project-level NMF (row of H matrix)."""

    __tablename__ = "project_topics"
    __table_args__ = (Index("idx_topics_project", "project_id"),)

    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    topic_index: Mapped[int] = mapped_column(Integer, nullable=False)
    top_keywords: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    weight_percentage: Mapped[float] = mapped_column(Float, default=0.0, server_default="0.0")

    project: Mapped["Project"] = relationship(back_populates="topics")
