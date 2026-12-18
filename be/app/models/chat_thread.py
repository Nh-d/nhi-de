from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.ai_model import AIModel
    from app.models.chat_message import ChatMessage
    from app.models.project import Project
    from app.models.user import User


class ChatThread(Base):
    """Research chat session belonging to a user and project."""

    __tablename__ = "chat_thread"
    __table_args__ = (
        Index("idx_chat_thread_user", "user_id"),
        Index("idx_chat_thread_project", "project_id"),
    )

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    ai_model_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("ai_model.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), default="New Chat", server_default="New Chat")

    user: Mapped[User] = relationship(back_populates="chat_threads")
    project: Mapped[Project] = relationship(back_populates="chat_threads")
    ai_model: Mapped[AIModel | None] = relationship()
    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="thread", cascade="all, delete-orphan"
    )
