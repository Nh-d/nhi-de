from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.project_topic import ProjectTopic
    from app.models.resource import Resource


class Project(Base):
    """Research workspace project."""

    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")

    resources: Mapped[list["Resource"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    topics: Mapped[list["ProjectTopic"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
