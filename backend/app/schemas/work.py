from datetime import datetime
from pydantic import BaseModel, Field

from app.models.enums import CategoryScope, SerialStatus, WorkStatus, WorkType
from app.schemas.auth import UserBrief


class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    scope: CategoryScope
    description: str | None = None
    sort_order: int
    is_active: bool

    model_config = {"from_attributes": True}


class TagOut(BaseModel):
    id: int
    name: str
    slug: str
    is_featured: bool
    usage_count: int

    model_config = {"from_attributes": True}


class WorkCardOut(BaseModel):
    id: int
    work_type: WorkType
    title: str
    summary: str | None = None
    excerpt: str | None = None
    cover_url: str | None = None
    status: WorkStatus
    serial_status: SerialStatus | None = None
    word_count: int
    view_count: int
    like_count: int = 0
    comment_count: int = 0
    is_featured: bool
    featured_order: int = 0
    published_at: datetime | None = None
    last_chapter_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    author: UserBrief
    category: CategoryOut | None = None
    tags: list[TagOut] = []
    chapter_count: int = 0
    latest_chapter_id: int | None = None
    latest_chapter_title: str | None = None
    has_pending_revision: bool = False


class ChapterSummaryOut(BaseModel):
    id: int
    work_id: int
    title: str
    sort_order: int
    word_count: int
    status: WorkStatus
    published_at: datetime | None = None
    updated_at: datetime
    has_pending_revision: bool = False


class WorkDetailPublicOut(WorkCardOut):
    content_html: str | None = None
    chapters: list[ChapterSummaryOut] = []
    bookmarked: bool = False
    liked: bool = False
    last_chapter_id: int | None = None


class ChapterReadOut(BaseModel):
    id: int
    work_id: int
    work_title: str
    author: UserBrief
    title: str
    sort_order: int
    word_count: int
    content_html: str
    published_at: datetime | None = None
    prev_chapter: ChapterSummaryOut | None = None
    next_chapter: ChapterSummaryOut | None = None


class WorkCreateRequest(BaseModel):
    work_type: WorkType
    title: str = Field(..., min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    category_id: int | None = None
    cover_url: str | None = Field(default=None, max_length=500)
    serial_status: SerialStatus | None = None
    tag_ids: list[int] = Field(default_factory=list)
    tag_names: list[str] = Field(default_factory=list)
    content_html: str = ""


class WorkUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    category_id: int | None = None
    clear_category: bool = False
    cover_url: str | None = Field(default=None, max_length=500)
    serial_status: SerialStatus | None = None
    tag_ids: list[int] | None = None
    tag_names: list[str] | None = None


class SingleDraftSaveRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    category_id: int | None = None
    clear_category: bool = False
    cover_url: str | None = Field(default=None, max_length=500)
    tag_ids: list[int] | None = None
    tag_names: list[str] | None = None
    content_html: str = ""


class StudioWorkDetailOut(WorkCardOut):
    content_html: str = ""
    draft_title: str | None = None
    draft_summary: str | None = None
    draft_cover_url: str | None = None
    draft_tag_names: list[str] | None = None
    draft_content_html: str = ""
    chapters: list[ChapterSummaryOut] = []
    notice: str | None = None


class ChapterCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content_html: str = ""


class ChapterDraftSaveRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content_html: str = ""


class StudioChapterDetailOut(ChapterSummaryOut):
    content_html: str = ""
    draft_title: str | None = None
    draft_content_html: str = ""


class ChapterReorderRequest(BaseModel):
    chapter_ids: list[int] = Field(..., min_length=1)


class SubmitResultOut(BaseModel):
    id: int
    status: WorkStatus
    published_directly: bool
    has_pending_revision: bool = False
    message: str


class PaginatedWorksOut(BaseModel):
    items: list[WorkCardOut]
    total: int
    page: int
    page_size: int
