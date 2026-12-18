from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.chat_thread import ChatThread
    from app.models.project_topic import ProjectTopic
    from app.models.resource import Resource
    from app.models.user import User


class Project(Base):
    """Research workspace project."""

    __tablename__ = "projects"
    __table_args__ = (Index("idx_projects_user", "user_id"),)

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("user.id", name="fk_projects_user_id", ondelete="CASCADE"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")

    user: Mapped[User | None] = relationship(back_populates="projects")
    resources: Mapped[list[Resource]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    topics: Mapped[list[ProjectTopic]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    chat_threads: Mapped[list[ChatThread]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
