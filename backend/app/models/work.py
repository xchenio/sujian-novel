from datetime import datetime, timezone
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IDType, JSONType, UTCDateTime
from app.models.enums import WorkStatus


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Work(Base):
    __tablename__ = "works"
    __table_args__ = (
        Index("ix_works_public_feed", "status", "work_type", "published_at"),
        Index("ix_works_author_status", "author_id", "status"),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    work_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    author_id: Mapped[int] = mapped_column(IDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[int | None] = mapped_column(IDType, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=WorkStatus.DRAFT.value, index=True)
    serial_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    view_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    like_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    featured_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_chapter_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow, onupdate=utcnow)

    author = relationship("User", back_populates="works", lazy="selectin")
    category = relationship("Category", lazy="selectin")
    single_content = relationship("WorkContent", back_populates="work", uselist=False, cascade="all, delete-orphan", lazy="noload")
    chapters = relationship("Chapter", back_populates="work", cascade="all, delete-orphan", lazy="noload")
    tags = relationship("Tag", secondary="work_tags", lazy="selectin")


class WorkContent(Base):
    __tablename__ = "work_contents"

    work_id: Mapped[int] = mapped_column(IDType, ForeignKey("works.id", ondelete="CASCADE"), primary_key=True)
    content_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
    draft_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    draft_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    draft_cover_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    draft_tag_names: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    draft_content_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
    has_pending_revision: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow, onupdate=utcnow)

    work = relationship("Work", back_populates="single_content")


class Chapter(Base):
    __tablename__ = "chapters"
    __table_args__ = (
        Index("ix_chapters_work_order", "work_id", "sort_order"),
        Index("ix_chapters_work_status", "work_id", "status"),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    work_id: Mapped[int] = mapped_column(IDType, ForeignKey("works.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=WorkStatus.DRAFT.value, index=True)
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow, onupdate=utcnow)

    work = relationship("Work", back_populates="chapters")
    content = relationship("ChapterContent", back_populates="chapter", uselist=False, cascade="all, delete-orphan", lazy="noload")


class ChapterContent(Base):
    __tablename__ = "chapter_contents"

    chapter_id: Mapped[int] = mapped_column(IDType, ForeignKey("chapters.id", ondelete="CASCADE"), primary_key=True)
    content_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
    draft_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    draft_content_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
    has_pending_revision: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow, onupdate=utcnow)

    chapter = relationship("Chapter", back_populates="content")


class WorkTag(Base):
    __tablename__ = "work_tags"

    work_id: Mapped[int] = mapped_column(IDType, ForeignKey("works.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[int] = mapped_column(IDType, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)
