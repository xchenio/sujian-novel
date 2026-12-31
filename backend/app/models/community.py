from datetime import datetime, timezone
from sqlalchemy import Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IDType, JSONType, UTCDateTime
from app.models.enums import CommentStatus, FeaturedApplicationStatus


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ReviewRecord(Base):
    __tablename__ = "review_records"
    __table_args__ = (
        Index("ix_review_target", "target_type", "target_id", "created_at"),
        Index("ix_review_author", "author_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)  # work | chapter
    target_id: Mapped[int] = mapped_column(IDType, nullable=False)
    target_title: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    author_id: Mapped[int] = mapped_column(IDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reviewer_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # approve | reject | unpublish
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)

    reviewer = relationship("User", foreign_keys=[reviewer_id], lazy="selectin")


class Comment(Base):
    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_work_chapter", "work_id", "chapter_id", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    work_id: Mapped[int] = mapped_column(IDType, ForeignKey("works.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id: Mapped[int] = mapped_column(IDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("comments.id", ondelete="CASCADE"), nullable=True, index=True)
    reply_to_user_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=CommentStatus.VISIBLE.value)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)

    user = relationship("User", foreign_keys=[user_id], lazy="selectin")
    reply_to_user = relationship("User", foreign_keys=[reply_to_user_id], lazy="selectin")


class Bookmark(Base):
    __tablename__ = "bookmarks"

    user_id: Mapped[int] = mapped_column(IDType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    work_id: Mapped[int] = mapped_column(IDType, ForeignKey("works.id", ondelete="CASCADE"), primary_key=True)
    last_chapter_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True)
    scroll_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow, onupdate=utcnow)

    work = relationship("Work", lazy="selectin")


class WorkLike(Base):
    __tablename__ = "work_likes"

    user_id: Mapped[int] = mapped_column(IDType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    work_id: Mapped[int] = mapped_column(IDType, ForeignKey("works.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)


class SiteSetting(Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    updated_by: Mapped[int | None] = mapped_column(IDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    actor_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_id: Mapped[int | None] = mapped_column(IDType, nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)

    actor = relationship("User", lazy="selectin")


class FeaturedAuthorApplication(Base):
    __tablename__ = "featured_author_applications"
    __table_args__ = (
        Index("ix_featured_app_user_status", "user_id", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(IDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    sample_work_ids: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=FeaturedApplicationStatus.PENDING.value, index=True
    )
    reviewer_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    applicant = relationship("User", foreign_keys=[user_id], lazy="selectin")
    reviewer = relationship("User", foreign_keys=[reviewer_id], lazy="selectin")
