from datetime import datetime
from pydantic import BaseModel, Field

from app.models.enums import ReviewAction, UserRole
from app.schemas.auth import UserBrief
from app.schemas.work import CategoryOut, TagOut, WorkCardOut


class CommentCreateRequest(BaseModel):
    work_id: int
    chapter_id: int | None = None
    parent_id: int | None = None
    content: str = Field(..., min_length=1, max_length=1500)
    captcha_token: str | None = Field(default=None, max_length=2048)
    captcha_answer: str | None = Field(default=None, max_length=32)
    website: str | None = Field(default=None, max_length=200)


class CommentOut(BaseModel):
    id: int
    work_id: int
    chapter_id: int | None = None
    parent_id: int | None = None
    content: str
    status: str = "visible"
    created_at: datetime
    user: UserBrief
    reply_to_user: UserBrief | None = None
    replies: list["CommentOut"] = []


class BookmarkUpdateRequest(BaseModel):
    last_chapter_id: int | None = None
    scroll_ratio: float = Field(default=0.0, ge=0.0, le=1.0)


class BookmarkOut(BaseModel):
    work_id: int
    last_chapter_id: int | None = None
    scroll_ratio: float
    updated_at: datetime
    work: WorkCardOut


class ReviewActionRequest(BaseModel):
    target_type: str = Field(..., pattern="^(work|chapter)$")
    target_id: int
    action: ReviewAction
    reason: str | None = Field(default=None, max_length=1000)


class ReviewQueueItemOut(BaseModel):
    target_type: str
    target_id: int
    work_id: int
    work_type: str
    title: str
    parent_work_title: str | None = None
    summary: str | None = None
    cover_url: str | None = None
    word_count: int
    is_revision: bool = False
    author: UserBrief
    submitted_at: datetime


class ReviewDetailOut(ReviewQueueItemOut):
    draft_content_html: str
    published_content_html: str | None = None
    category: CategoryOut | None = None
    tags: list[TagOut] = []


class ReviewRecordOut(BaseModel):
    id: int
    target_type: str
    target_id: int
    target_title: str
    action: str
    reason: str | None = None
    reviewer: UserBrief | None = None
    created_at: datetime


class PublicSiteStatsOut(BaseModel):
    users_total: int = 0
    works_total: int = 0
    singles_total: int = 0
    collections_total: int = 0
    total_words: int = 0
    views_total: int = 0
    likes_total: int = 0
    comments_total: int = 0
    weekly_published: int = 0


class HomeDataOut(BaseModel):
    site_info: dict
    features: dict
    site_stats: PublicSiteStatsOut
    featured_works: list[WorkCardOut]
    latest_singles: list[WorkCardOut]
    latest_collections: list[WorkCardOut]
    categories: list[CategoryOut]
    featured_tags: list[TagOut]


class FeatureWorkRequest(BaseModel):
    is_featured: bool
    featured_order: int = 0


class LikeToggleRequest(BaseModel):
    action: str | None = Field(default=None, pattern="^(like|unlike)$")


class AdminWorkMetricsUpdate(BaseModel):
    view_count: int | None = Field(default=None, ge=0, le=100_000_000)
    like_count: int | None = Field(default=None, ge=0, le=100_000_000)


class AdminWorkMetaUpdate(BaseModel):
    author_id: int | None = Field(default=None, ge=1)
    published_at: datetime | None = None
    sync_last_chapter_at: bool = True


class FeaturedApplicationCreateRequest(BaseModel):
    reason: str = Field(..., min_length=10, max_length=1500)
    sample_work_ids: list[int] = Field(default_factory=list, max_length=5)


class FeaturedApplicationReviewRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$")
    note: str | None = Field(default=None, max_length=1000)


class AdminUserOut(BaseModel):
    id: int
    email: str
    nickname: str
    avatar_url: str | None = None
    bio: str | None = None
    role: UserRole
    is_active: bool
    email_verified_at: datetime | None = None
    created_at: datetime
    work_count: int = 0


class AdminUserRoleUpdate(BaseModel):
    role: UserRole


class AdminUserStatusUpdate(BaseModel):
    is_active: bool


class CategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    slug: str | None = Field(default=None, max_length=80)
    scope: str = Field(default="collection", pattern="^(collection|single|both)$")
    description: str | None = Field(default=None, max_length=200)
    sort_order: int = 0
    is_active: bool = True


class CategoryUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    slug: str | None = Field(default=None, max_length=80)
    scope: str | None = Field(default=None, pattern="^(collection|single|both)$")
    description: str | None = Field(default=None, max_length=200)
    sort_order: int | None = None
    is_active: bool | None = None


class TagCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    is_featured: bool = False


class TagUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    is_featured: bool | None = None


class TagMergeRequest(BaseModel):
    source_tag_id: int
    target_tag_id: int


class SiteSettingsUpdateRequest(BaseModel):
    site_info: dict | None = None
    features: dict | None = None
    smtp: dict | None = None
    review_notifications: dict | None = None
    storage: dict | None = None
    security: dict | None = None


class CommentModerateRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$")


class AuditLogOut(BaseModel):
    id: int
    action: str
    target_type: str
    target_id: int | None = None
    detail: dict | None = None
    ip_address: str | None = None
    actor: UserBrief | None = None
    created_at: datetime


class PaginatedAuditLogsOut(BaseModel):
    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int
    retention_days: int = 0


class AuditRetentionUpdateRequest(BaseModel):
    retention_days: int = Field(..., ge=0, le=3650)


class AuditCleanupRequest(BaseModel):
    older_than_days: int = Field(..., ge=1, le=3650)
