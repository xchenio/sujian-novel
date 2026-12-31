from enum import Enum


class UserRole(str, Enum):
    AUTHOR = "author"
    FEATURED_AUTHOR = "featured_author"
    EDITOR = "editor"
    SUPER_ADMIN = "super_admin"


EXEMPT_REVIEW_ROLES = {
    UserRole.FEATURED_AUTHOR,
    UserRole.EDITOR,
    UserRole.SUPER_ADMIN,
}

EDITOR_ROLES = {
    UserRole.EDITOR,
    UserRole.SUPER_ADMIN,
}


class WorkType(str, Enum):
    SINGLE = "single"
    COLLECTION = "collection"


class WorkStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    PUBLISHED = "published"
    REJECTED = "rejected"
    UNPUBLISHED = "unpublished"


class SerialStatus(str, Enum):
    ONGOING = "ongoing"
    COMPLETED = "completed"


class CategoryScope(str, Enum):
    COLLECTION = "collection"
    SINGLE = "single"
    BOTH = "both"


class CommentStatus(str, Enum):
    VISIBLE = "visible"
    PENDING = "pending"
    HIDDEN = "hidden"
    DELETED = "deleted"


class ReviewAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    UNPUBLISH = "unpublish"


class VerificationPurpose(str, Enum):
    REGISTER = "register"
    RESET_PASSWORD = "reset_password"
    CHANGE_EMAIL = "change_email"


class FeaturedApplicationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
