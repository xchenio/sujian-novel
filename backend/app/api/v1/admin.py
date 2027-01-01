from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
import shutil
import sys
import time
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image
from sqlalchemy import desc, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache_hook import revalidate_nuxt_paths
from app.core.config import APP_STARTED_AT, settings
from app.core.deps import require_roles
from app.core.sanitizer import make_slug, sanitize_plain_text, sanitize_safe_url
from app.db.session import get_db
from app.models import (
    AuditLog,
    Category,
    Chapter,
    ChapterContent,
    Comment,
    FeaturedAuthorApplication,
    SiteSetting,
    Tag,
    User,
    Work,
    WorkContent,
    WorkTag,
)
from app.models.enums import CommentStatus, FeaturedApplicationStatus, UserRole, WorkStatus, WorkType
from app.schemas.auth import UserBrief
from app.schemas.community import (
    AdminUserOut,
    AdminUserRoleUpdate,
    AdminUserStatusUpdate,
    AdminWorkMetaUpdate,
    AdminWorkMetricsUpdate,
    AuditCleanupRequest,
    AuditLogOut,
    AuditRetentionUpdateRequest,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    CommentModerateRequest,
    FeaturedApplicationReviewRequest,
    PaginatedAuditLogsOut,
    SiteSettingsUpdateRequest,
    TagCreateRequest,
    TagMergeRequest,
    TagUpdateRequest,
)
from app.schemas.work import CategoryOut, PaginatedWorksOut, TagOut, WorkCardOut
from app.services.anti_abuse import (
    BUILTIN_DISPOSABLE_DOMAINS,
    COMMON_EMAIL_WHITELIST,
    get_security_config,
    sanitize_security_config,
)
from app.services.audit import (
    get_audit_retention_days,
    prune_audit_logs_older_than,
    record_audit,
)
from app.services.backup import (
    delete_backup_record,
    get_backup_config,
    is_valid_backup_filename,
    run_website_backup,
    sanitize_backup_config,
)
from app.services.email import (
    get_review_notification_config,
    notify_featured_application_result_background,
    send_review_alert_emails,
)
from app.services.quote_client import clear_quote_cache, probe_many_sources
from app.services.storage import (
    generate_dated_upload_target,
    get_storage_config,
    is_qiniu_upload_ready,
    normalize_domain,
    normalize_key_prefix,
    save_image_dual,
    sync_local_uploads_to_qiniu,
    test_qiniu_connection,
)
from app.services.work_helpers import build_work_cards, get_feature_flags, get_site_info

router = APIRouter(prefix="/admin", tags=["SuperAdmin"])
admin_dep = require_roles(UserRole.SUPER_ADMIN)


@router.get("/stats")
async def get_dashboard_stats(
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    users_total = (await db.execute(select(func.count(User.id)))).scalar_one()
    singles_pub = (
        await db.execute(
            select(func.count(Work.id)).where(
                Work.work_type == WorkType.SINGLE.value, Work.status == WorkStatus.PUBLISHED.value
            )
        )
    ).scalar_one()
    collections_pub = (
        await db.execute(
            select(func.count(Work.id)).where(
                Work.work_type == WorkType.COLLECTION.value, Work.status == WorkStatus.PUBLISHED.value
            )
        )
    ).scalar_one()
    pending_works = (
        await db.execute(select(func.count(Work.id)).where(Work.status == WorkStatus.PENDING_REVIEW.value))
    ).scalar_one()
    pending_revs = (
        await db.execute(
            select(func.count(WorkContent.work_id)).where(WorkContent.has_pending_revision.is_(True))
        )
    ).scalar_one()
    pending_chapters = (
        await db.execute(
            select(func.count(Chapter.id)).where(Chapter.status == WorkStatus.PENDING_REVIEW.value)
        )
    ).scalar_one()
    pending_ch_revs = (
        await db.execute(
            select(func.count(ChapterContent.chapter_id)).where(ChapterContent.has_pending_revision.is_(True))
        )
    ).scalar_one()
    comments_total = (
        await db.execute(select(func.count(Comment.id)).where(Comment.status == CommentStatus.VISIBLE.value))
    ).scalar_one()
    views_total = (await db.execute(select(func.coalesce(func.sum(Work.view_count), 0)))).scalar_one()
    likes_total = (await db.execute(select(func.coalesce(func.sum(Work.like_count), 0)))).scalar_one()

    return {
        "users_total": int(users_total),
        "singles_published": int(singles_pub),
        "collections_published": int(collections_pub),
        "pending_reviews": int(pending_works + pending_revs + pending_chapters + pending_ch_revs),
        "comments_total": int(comments_total),
        "views_total": int(views_total),
        "likes_total": int(likes_total),
    }


def _calc_storage_metrics() -> tuple[str, float, float, int]:
    """Return (db_engine_label, db_size_mb, uploads_size_mb, uploads_file_count)."""
    db_url = settings.DATABASE_URL
    db_size_mb = 0.0
    if db_url.startswith("sqlite"):
        db_engine = "SQLite (WAL)"
        raw_path = db_url.split("///", 1)[-1] if "///" in db_url else ""
        if raw_path and raw_path != ":memory:":
            p = Path(raw_path)
            if p.exists():
                total_bytes = p.stat().st_size
                for suffix in ("-wal", "-shm"):
                    extra = Path(f"{raw_path}{suffix}")
                    if extra.exists():
                        total_bytes += extra.stat().st_size
                db_size_mb = round(total_bytes / (1024 * 1024), 2)
    else:
        db_engine = "PostgreSQL"

    uploads_bytes = 0
    uploads_count = 0
    up_dir = settings.upload_path
    if up_dir.exists():
        for f in up_dir.rglob("*"):
            if f.is_file():
                uploads_count += 1
                try:
                    uploads_bytes += f.stat().st_size
                except OSError:
                    pass
    uploads_size_mb = round(uploads_bytes / (1024 * 1024), 2)
    return db_engine, db_size_mb, uploads_size_mb, uploads_count


@router.get("/overview")
async def get_admin_overview(
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    """Comprehensive site overview: stats, SEO readiness diagnostics, system health, and security posture."""
    t0 = time.perf_counter()
    await db.execute(text("SELECT 1"))
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 1)

    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)

    # 1. Core stats & role distribution
    role_rows = (await db.execute(select(User.role, func.count(User.id)).group_by(User.role))).all()
    role_counts = {str(r): int(c) for r, c in role_rows}
    users_total = sum(role_counts.values())

    singles_pub = int(
        (
            await db.execute(
                select(func.count(Work.id)).where(
                    Work.work_type == WorkType.SINGLE.value, Work.status == WorkStatus.PUBLISHED.value
                )
            )
        ).scalar_one()
    )
    collections_pub = int(
        (
            await db.execute(
                select(func.count(Work.id)).where(
                    Work.work_type == WorkType.COLLECTION.value, Work.status == WorkStatus.PUBLISHED.value
                )
            )
        ).scalar_one()
    )
    chapters_pub = int(
        (
            await db.execute(
                select(func.count(Chapter.id))
                .join(Work, Work.id == Chapter.work_id)
                .where(Work.status == WorkStatus.PUBLISHED.value, Chapter.status == WorkStatus.PUBLISHED.value)
            )
        ).scalar_one()
    )
    drafts_total = int(
        (await db.execute(select(func.count(Work.id)).where(Work.status == WorkStatus.DRAFT.value))).scalar_one()
    )
    total_words = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(Work.word_count), 0)).where(
                    Work.status == WorkStatus.PUBLISHED.value
                )
            )
        ).scalar_one()
    )
    pending_works = int(
        (await db.execute(select(func.count(Work.id)).where(Work.status == WorkStatus.PENDING_REVIEW.value))).scalar_one()
    )
    pending_revs = int(
        (
            await db.execute(
                select(func.count(WorkContent.work_id))
                .join(Work, Work.id == WorkContent.work_id)
                .where(Work.status == WorkStatus.PUBLISHED.value, WorkContent.has_pending_revision.is_(True))
            )
        ).scalar_one()
    )
    pending_chapters = int(
        (await db.execute(select(func.count(Chapter.id)).where(Chapter.status == WorkStatus.PENDING_REVIEW.value))).scalar_one()
    )
    pending_ch_revs = int(
        (
            await db.execute(
                select(func.count(ChapterContent.chapter_id))
                .join(Chapter, Chapter.id == ChapterContent.chapter_id)
                .where(Chapter.status == WorkStatus.PUBLISHED.value, ChapterContent.has_pending_revision.is_(True))
            )
        ).scalar_one()
    )
    comments_total = int(
        (await db.execute(select(func.count(Comment.id)).where(Comment.status == CommentStatus.VISIBLE.value))).scalar_one()
    )
    pending_comments_total = int(
        (await db.execute(select(func.count(Comment.id)).where(Comment.status == CommentStatus.PENDING.value))).scalar_one()
    )
    pending_featured_apps = int(
        (
            await db.execute(
                select(func.count(FeaturedAuthorApplication.id)).where(
                    FeaturedAuthorApplication.status == FeaturedApplicationStatus.PENDING.value
                )
            )
        ).scalar_one()
    )
    views_total = int((await db.execute(select(func.coalesce(func.sum(Work.view_count), 0)))).scalar_one())
    likes_total = int((await db.execute(select(func.coalesce(func.sum(Work.like_count), 0)))).scalar_one())

    weekly_singles = int(
        (
            await db.execute(
                select(func.count(Work.id)).where(
                    Work.work_type == WorkType.SINGLE.value,
                    Work.status == WorkStatus.PUBLISHED.value,
                    Work.published_at >= week_ago,
                )
            )
        ).scalar_one()
    )
    weekly_chapters = int(
        (
            await db.execute(
                select(func.count(Chapter.id)).where(
                    Chapter.status == WorkStatus.PUBLISHED.value,
                    Chapter.published_at >= week_ago,
                )
            )
        ).scalar_one()
    )

    # 2. SEO diagnostics
    site_info = await get_site_info(db)
    features = await get_feature_flags(db)
    storage_cfg = await get_storage_config(db)
    security_cfg = await get_security_config(db)
    qiniu_active = is_qiniu_upload_ready(storage_cfg)
    smtp_row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "smtp"))).scalar_one_or_none()
    smtp_cfg = dict(smtp_row.value or {}) if smtp_row and isinstance(smtp_row.value, dict) else {}
    smtp_configured = bool((smtp_cfg.get("host") or settings.SMTP_HOST or "").strip())

    active_authors = int(
        (
            await db.execute(
                select(func.count(func.distinct(Work.author_id))).where(Work.status == WorkStatus.PUBLISHED.value)
            )
        ).scalar_one()
    )
    sitemap_url_count = 3 + singles_pub + collections_pub + chapters_pub + active_authors

    site_url = (site_info.get("site_url") or "").strip().rstrip("/")
    has_description = len((site_info.get("description") or "").strip()) >= 12
    has_keywords = bool((site_info.get("seo_keywords") or "").strip())

    seo_checks = [
        {
            "key": "sitemap_robots",
            "label": "动态 Sitemap & Robots.txt",
            "status": "ok",
            "detail": f"已就绪，动态收录 {sitemap_url_count} 条公开页面 URL，并屏蔽后台与登录路径",
        },
        {
            "key": "og_jsonld",
            "label": "Open Graph / JSON-LD 结构化数据",
            "status": "ok",
            "detail": "首页、单篇、文集、章节与作者页均输出规范标签与 Schema.org 数据",
        },
        {
            "key": "meta_desc",
            "label": "站点简介与 SEO 关键词",
            "status": "ok" if (has_description and has_keywords) else "warn",
            "detail": "站点描述与关键词配置完整" if (has_description and has_keywords) else "建议在「基础与备案」完善站点简介（12字以上）与 SEO 关键词",
        },
        {
            "key": "ssr_noindex",
            "label": "SSR 直出与隐私路径屏蔽",
            "status": "ok",
            "detail": "公开阅读页采用 Nuxt 3 服务端直出；后台、创作台与登录页自动输出 noindex 防抓取",
        },
    ]
    seo_ok_count = sum(1 for c in seo_checks if c["status"] == "ok")
    seo_score = round((seo_ok_count / len(seo_checks)) * 100)

    # 3. Health & storage
    db_engine, db_size_mb, uploads_size_mb, uploads_file_count = _calc_storage_metrics()
    uptime_seconds = max(0, int((now - APP_STARTED_AT).total_seconds()))
    hitokoto_sources = site_info.get("hitokoto_sources") or []
    hitokoto_enabled_count = sum(
        1 for s in hitokoto_sources if isinstance(s, dict) and s.get("enabled") and str(s.get("url") or "").strip()
    )

    # 4. Security posture checks
    jwt_is_strong = (
        len(settings.JWT_SECRET_KEY) >= 32
        and "dev-local" not in settings.JWT_SECRET_KEY.lower()
        and "change" not in settings.JWT_SECRET_KEY.lower()
    )
    sec_provider = security_cfg.get("captcha_provider", "math")
    anti_abuse_active = sec_provider != "none" or bool(security_cfg.get("block_disposable_email", True))
    provider_labels = {"none": "未开人机验证", "math": "内置算术图形验证码", "turnstile": "Cloudflare Turnstile"}
    security_checks = [
        {
            "key": "anti_abuse",
            "label": "防恶意注册与防垃圾评论风控",
            "status": "ok" if anti_abuse_active else "warn",
            "detail": (
                f"当前验证方式：{provider_labels.get(sec_provider, sec_provider)}；"
                f"临时邮箱拦截{'已开启' if security_cfg.get('block_disposable_email') else '已关闭'}、"
                f"评论外链拦截{'已开启' if security_cfg.get('comment_block_links') else '已关闭'}、"
                f"违禁词库 {len(security_cfg.get('blocked_keywords') or [])} 条"
            ),
        },
        {
            "key": "xss_url",
            "label": "XSS HTML 净化与安全 URL 校验",
            "status": "ok",
            "detail": "正文采用 nh3 严格白名单清洗，封面/头像/图标链接屏蔽 javascript: 与 data:",
        },
        {
            "key": "rate_limit",
            "label": "高频接口滑动窗口限流与防爆破",
            "status": "ok",
            "detail": "登录防爆破锁定 + 防时序枚举、OTP 试错限制、评论/点赞/浏览速率保护均已启用",
        },
        {
            "key": "csrf_cookie",
            "label": "CSRF 来源校验与 HttpOnly Cookie",
            "status": "ok",
            "detail": "写操作强制校验 Origin/Referer，双令牌采用 HttpOnly + SameSite=Lax 与刷新轮换",
        },
        {
            "key": "headers_upload",
            "label": "安全响应头、8MB 体量上限与上传重编码",
            "status": "ok",
            "detail": "全站输出 XFO/nosniff/Permissions-Policy/COOP；图片经 Pillow 重编码为 WebP；外链防 SSRF",
        },
        {
            "key": "jwt_secret",
            "label": "JWT 签名密钥强度",
            "status": "ok" if jwt_is_strong else "warn",
            "detail": "已使用高强度独立密钥" if jwt_is_strong else "当前为本地默认开发密钥，部署到公网前请务必修改环境变量 JWT_SECRET_KEY",
        },
        {
            "key": "https_debug",
            "label": "生产 HTTPS Cookie 与 Debug 模式",
            "status": "ok" if (settings.COOKIE_SECURE and not settings.DEBUG) else "warn",
            "detail": (
                "已启用 HTTPS 安全 Cookie 且关闭 API 调试文档"
                if (settings.COOKIE_SECURE and not settings.DEBUG)
                else "当前为本地开发配置（DEBUG=true / HTTP），公网部署请开启 COOKIE_SECURE=true 并设 DEBUG=false"
            ),
        },
    ]
    sec_ok_count = sum(1 for c in security_checks if c["status"] == "ok")
    security_score = round((sec_ok_count / len(security_checks)) * 100)

    overall_health = "healthy" if db_latency_ms < 250 else "warning"

    return {
        "stats": {
            "users_total": users_total,
            "role_counts": {
                "super_admin": role_counts.get(UserRole.SUPER_ADMIN.value, 0),
                "editor": role_counts.get(UserRole.EDITOR.value, 0),
                "featured_author": role_counts.get(UserRole.FEATURED_AUTHOR.value, 0),
                "author": role_counts.get(UserRole.AUTHOR.value, 0),
            },
            "singles_published": singles_pub,
            "collections_published": collections_pub,
            "chapters_published": chapters_pub,
            "drafts_total": drafts_total,
            "total_words": total_words,
            "pending_reviews": pending_works + pending_revs + pending_chapters + pending_ch_revs,
            "pending_comments": pending_comments_total,
            "pending_featured_applications": pending_featured_apps,
            "comments_total": comments_total,
            "views_total": views_total,
            "likes_total": likes_total,
            "weekly_published": weekly_singles + weekly_chapters,
        },
        "seo": {
            "score": seo_score,
            "site_url": site_url,
            "has_description": has_description,
            "has_keywords": has_keywords,
            "sitemap_url_count": sitemap_url_count,
            "checks": seo_checks,
        },
        "storage": {
            "qiniu_enabled": qiniu_active,
            "qiniu_bucket": storage_cfg.get("qiniu_bucket") or "",
            "qiniu_domain": storage_cfg.get("qiniu_domain") or "",
            "qiniu_region": storage_cfg.get("qiniu_region") or "z0",
            "qiniu_key_prefix": (storage_cfg.get("qiniu_key_prefix") or "").rstrip("/"),
            "local_size_mb": uploads_size_mb,
            "local_file_count": uploads_file_count,
            "naming_rule": "年/月/日 · 日期+6位随机",
        },
        "health": {
            "status": overall_health,
            "db_ok": True,
            "db_latency_ms": db_latency_ms,
            "db_engine": db_engine,
            "db_size_mb": db_size_mb,
            "uploads_size_mb": uploads_size_mb,
            "uploads_file_count": uploads_file_count,
            "uptime_seconds": uptime_seconds,
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "env": settings.ENV,
            "debug": settings.DEBUG,
            "smtp_configured": smtp_configured,
            "qiniu_enabled": qiniu_active,
            "qiniu_domain": storage_cfg.get("qiniu_domain") if qiniu_active else "",
            "hitokoto_enabled": bool(site_info.get("enable_hitokoto", True)),
            "hitokoto_enabled_count": hitokoto_enabled_count,
            "allow_registration": bool(features.get("allow_registration", True)),
            "allow_comments": bool(features.get("allow_comments", True)),
            "captcha_provider": sec_provider,
            "pending_comments": pending_comments_total,
        },
        "security": {
            "score": security_score,
            "checks": security_checks,
        },
    }


# ---------- Users & Roles Management ----------

@router.get("/users")
async def list_users(
    q: str | None = None,
    role: UserRole | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=200),
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User)
    count_stmt = select(func.count(User.id))
    if q and q.strip():
        kw = f"%{q.strip()}%"
        cond = or_(User.nickname.ilike(kw), User.email.ilike(kw))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if role:
        stmt = stmt.where(User.role == role.value)
        count_stmt = count_stmt.where(User.role == role.value)

    total = int((await db.execute(count_stmt)).scalar_one())
    users = (
        await db.execute(
            stmt.order_by(desc(User.created_at), desc(User.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    uids = [u.id for u in users]
    counts: dict[int, int] = {}
    if uids:
        rows = (
            await db.execute(
                select(Work.author_id, func.count(Work.id))
                .where(Work.author_id.in_(uids))
                .group_by(Work.author_id)
            )
        ).all()
        counts = {uid: int(cnt) for uid, cnt in rows}

    items = [
        AdminUserOut(
            id=u.id,
            email=u.email,
            nickname=u.nickname,
            avatar_url=u.avatar_url,
            bio=u.bio,
            role=u.role,
            is_active=u.is_active,
            email_verified_at=u.email_verified_at,
            created_at=u.created_at,
            work_count=counts.get(u.id, 0),
        )
        for u in users
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/users/{user_id}/role", response_model=AdminUserOut)
async def update_user_role(
    user_id: int,
    body: AdminUserRoleUpdate,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在")
    if target.id == admin.id and body.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail="不能降级当前登录的超级管理员自己")

    old_role = target.role
    target.role = body.role.value
    await record_audit(
        db,
        actor_id=admin.id,
        action="change_user_role",
        target_type="user",
        target_id=target.id,
        detail={"email": target.email, "from": old_role, "to": body.role.value},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    await db.refresh(target)
    wc = (await db.execute(select(func.count(Work.id)).where(Work.author_id == target.id))).scalar_one()
    return AdminUserOut(
        id=target.id,
        email=target.email,
        nickname=target.nickname,
        avatar_url=target.avatar_url,
        bio=target.bio,
        role=target.role,
        is_active=target.is_active,
        email_verified_at=target.email_verified_at,
        created_at=target.created_at,
        work_count=int(wc),
    )


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: int,
    body: AdminUserStatusUpdate,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在")
    if target.id == admin.id:
        raise HTTPException(status_code=400, detail="不能停用当前登录的超级管理员自己")

    target.is_active = body.is_active
    await record_audit(
        db,
        actor_id=admin.id,
        action="toggle_user_status",
        target_type="user",
        target_id=target.id,
        detail={"email": target.email, "is_active": body.is_active},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"id": target.id, "is_active": target.is_active}


# ---------- All Works Management ----------

@router.get("/works", response_model=PaginatedWorksOut)
async def list_all_works(
    work_type: WorkType | None = None,
    work_status: WorkStatus | None = Query(default=None, alias="status"),
    is_featured: bool | None = None,
    q: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=6, ge=1, le=50),
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Work)
    count_stmt = select(func.count(Work.id))
    if work_type:
        stmt = stmt.where(Work.work_type == work_type.value)
        count_stmt = count_stmt.where(Work.work_type == work_type.value)
    if work_status:
        stmt = stmt.where(Work.status == work_status.value)
        count_stmt = count_stmt.where(Work.status == work_status.value)
    if is_featured is not None:
        stmt = stmt.where(Work.is_featured.is_(is_featured))
        count_stmt = count_stmt.where(Work.is_featured.is_(is_featured))
    if q and q.strip():
        kw = f"%{q.strip()}%"
        stmt = stmt.where(Work.title.ilike(kw))
        count_stmt = count_stmt.where(Work.title.ilike(kw))

    total = int((await db.execute(count_stmt)).scalar_one())
    rows = (
        await db.execute(
            stmt.order_by(desc(Work.updated_at), desc(Work.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = await build_work_cards(db, list(rows), include_draft_chapters=True)
    return PaginatedWorksOut(items=items, total=total, page=page, page_size=page_size)


@router.patch("/works/{work_id}/metrics")
async def admin_adjust_work_metrics(
    work_id: int,
    body: AdminWorkMetricsUpdate,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    work = (await db.execute(select(Work).where(Work.id == work_id))).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")

    old_views = int(work.view_count)
    old_likes = int(work.like_count)
    if body.view_count is not None:
        work.view_count = body.view_count
    if body.like_count is not None:
        work.like_count = body.like_count

    await record_audit(
        db,
        actor_id=admin.id,
        action="adjust_work_metrics",
        target_type="work",
        target_id=work.id,
        detail={
            "title": work.title,
            "view_count": {"from": old_views, "to": int(work.view_count)},
            "like_count": {"from": old_likes, "to": int(work.like_count)},
        },
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    background_tasks.add_task(
        revalidate_nuxt_paths,
        ["/", "/singles", "/collections", f"/singles/{work.id}", f"/collections/{work.id}"],
    )
    return {"id": work.id, "view_count": int(work.view_count), "like_count": int(work.like_count)}


@router.patch("/works/{work_id}/meta")
async def admin_adjust_work_meta(
    work_id: int,
    body: AdminWorkMetaUpdate,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    work = (await db.execute(select(Work).where(Work.id == work_id))).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")

    old_author_id = work.author_id
    old_author_name = work.author.nickname if work.author else str(work.author_id)
    old_pub = work.published_at.isoformat() if work.published_at else None
    changes: dict = {"title": work.title}

    if body.author_id is not None and body.author_id != work.author_id:
        new_author = (await db.execute(select(User).where(User.id == body.author_id))).scalar_one_or_none()
        if not new_author:
            raise HTTPException(status_code=404, detail="目标作者账号不存在")
        work.author_id = new_author.id
        changes["author"] = {"from": f"{old_author_name}(#{old_author_id})", "to": f"{new_author.nickname}(#{new_author.id})"}

    if body.published_at is not None:
        new_pub = body.published_at
        if new_pub.tzinfo is None:
            new_pub = new_pub.replace(tzinfo=timezone.utc)
        else:
            new_pub = new_pub.astimezone(timezone.utc)
        work.published_at = new_pub
        if work.work_type == WorkType.COLLECTION.value and body.sync_last_chapter_at:
            work.last_chapter_at = new_pub
        changes["published_at"] = {"from": old_pub, "to": new_pub.isoformat()}

    await record_audit(
        db,
        actor_id=admin.id,
        action="adjust_work_meta",
        target_type="work",
        target_id=work.id,
        detail=changes,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    await db.refresh(work)
    background_tasks.add_task(
        revalidate_nuxt_paths,
        ["/", "/singles", "/collections", f"/singles/{work.id}", f"/collections/{work.id}", f"/author/{old_author_id}", f"/author/{work.author_id}"],
    )
    return {
        "id": work.id,
        "author_id": work.author_id,
        "published_at": work.published_at.isoformat() if work.published_at else None,
        "last_chapter_at": work.last_chapter_at.isoformat() if work.last_chapter_at else None,
    }


# ---------- Featured Author Applications ----------

@router.get("/featured-applications/count")
async def admin_featured_applications_count(
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    cnt = int(
        (
            await db.execute(
                select(func.count(FeaturedAuthorApplication.id)).where(
                    FeaturedAuthorApplication.status == FeaturedApplicationStatus.PENDING.value
                )
            )
        ).scalar_one()
    )
    return {"pending_count": cnt}


@router.get("/featured-applications")
async def admin_list_featured_applications(
    status_filter: str = Query(default="all", alias="status", pattern="^(all|pending|approved|rejected)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(FeaturedAuthorApplication)
    count_stmt = select(func.count(FeaturedAuthorApplication.id))
    if status_filter != "all":
        stmt = stmt.where(FeaturedAuthorApplication.status == status_filter)
        count_stmt = count_stmt.where(FeaturedAuthorApplication.status == status_filter)
    total = int((await db.execute(count_stmt)).scalar_one())
    rows = (
        await db.execute(
            stmt.order_by(desc(FeaturedAuthorApplication.created_at), desc(FeaturedAuthorApplication.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    user_ids = list({r.user_id for r in rows})
    sample_ids = list({wid for r in rows for wid in (r.sample_work_ids or []) if isinstance(wid, int)})

    work_stats: dict[int, tuple[int, int]] = {}
    if user_ids:
        stat_rows = (
            await db.execute(
                select(
                    Work.author_id,
                    func.count(Work.id),
                    func.coalesce(func.sum(Work.word_count), 0),
                )
                .where(Work.author_id.in_(user_ids), Work.status == WorkStatus.PUBLISHED.value)
                .group_by(Work.author_id)
            )
        ).all()
        work_stats = {int(uid): (int(cnt), int(words)) for uid, cnt, words in stat_rows}

    sample_map: dict[int, dict] = {}
    if sample_ids:
        sws = (await db.execute(select(Work).where(Work.id.in_(sample_ids)))).scalars().all()
        sample_map = {
            w.id: {"id": w.id, "title": w.title, "work_type": w.work_type, "word_count": w.word_count}
            for w in sws
        }

    items = [
        {
            "id": r.id,
            "status": r.status,
            "reason": r.reason,
            "review_note": r.review_note,
            "created_at": r.created_at,
            "reviewed_at": r.reviewed_at,
            "applicant": {
                **UserBrief.model_validate(r.applicant).model_dump(),
                "email": r.applicant.email,
                "created_at": r.applicant.created_at,
                "published_works": work_stats.get(r.user_id, (0, 0))[0],
                "published_words": work_stats.get(r.user_id, (0, 0))[1],
            },
            "reviewer": UserBrief.model_validate(r.reviewer).model_dump() if r.reviewer else None,
            "sample_works": [sample_map[wid] for wid in (r.sample_work_ids or []) if wid in sample_map],
        }
        for r in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/featured-applications/{app_id}/review")
async def admin_review_featured_application(
    app_id: int,
    body: FeaturedApplicationReviewRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    app_row = (
        await db.execute(select(FeaturedAuthorApplication).where(FeaturedAuthorApplication.id == app_id))
    ).scalar_one_or_none()
    if not app_row:
        raise HTTPException(status_code=404, detail="申请记录不存在")
    if app_row.status != FeaturedApplicationStatus.PENDING.value:
        raise HTTPException(status_code=400, detail="该申请已被处理，请勿重复审批")

    clean_note = sanitize_plain_text(body.note or "")[:1000] or None
    if body.action == "reject" and not clean_note:
        raise HTTPException(status_code=400, detail="拒绝申请请填写说明，方便作者了解原因")

    applicant = (await db.execute(select(User).where(User.id == app_row.user_id))).scalar_one_or_none()
    if not applicant:
        raise HTTPException(status_code=404, detail="申请用户不存在")

    now = datetime.now(timezone.utc)
    approved = body.action == "approve"
    app_row.status = FeaturedApplicationStatus.APPROVED.value if approved else FeaturedApplicationStatus.REJECTED.value
    app_row.reviewer_id = admin.id
    app_row.review_note = clean_note
    app_row.reviewed_at = now

    if approved and UserRole(applicant.role) == UserRole.AUTHOR:
        applicant.role = UserRole.FEATURED_AUTHOR.value

    await record_audit(
        db,
        actor_id=admin.id,
        action=f"review_featured_application_{body.action}",
        target_type="featured_application",
        target_id=app_row.id,
        detail={"applicant_id": applicant.id, "applicant_nickname": applicant.nickname, "note": clean_note},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    background_tasks.add_task(
        notify_featured_application_result_background,
        applicant_email=applicant.email,
        applicant_nickname=applicant.nickname,
        approved=approved,
        note=clean_note,
    )
    return {
        "message": f"已通过 {applicant.nickname} 的特约作者申请并升级身份" if approved else f"已拒绝 {applicant.nickname} 的申请",
        "status": app_row.status,
    }


# ---------- Categories Management ----------

@router.get("/categories", response_model=list[CategoryOut])
async def admin_list_categories(
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(Category).order_by(Category.sort_order.asc(), Category.id.asc()))
    ).scalars().all()
    return [CategoryOut.model_validate(c) for c in rows]


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def admin_create_category(
    body: CategoryCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    clean_name = sanitize_plain_text(body.name)[:50]
    if not clean_name:
        raise HTTPException(status_code=400, detail="分类名不能为空")

    base_slug = make_slug(body.slug or clean_name, prefix="cat")
    slug = base_slug
    idx = 1
    while (await db.execute(select(Category.id).where(Category.slug == slug))).scalar_one_or_none():
        idx += 1
        slug = f"{base_slug}-{idx}"

    cat = Category(
        name=clean_name,
        slug=slug,
        scope=body.scope,
        description=sanitize_plain_text(body.description or "")[:200] or None,
        sort_order=body.sort_order,
        is_active=body.is_active,
    )
    db.add(cat)
    await db.flush()
    await record_audit(
        db,
        actor_id=admin.id,
        action="create_category",
        target_type="category",
        target_id=cat.id,
        detail={"name": cat.name, "scope": cat.scope},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    await db.refresh(cat)
    background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", "/collections"])
    return CategoryOut.model_validate(cat)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
async def admin_update_category(
    category_id: int,
    body: CategoryUpdateRequest,
    background_tasks: BackgroundTasks,
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    cat = (await db.execute(select(Category).where(Category.id == category_id))).scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="分类不存在")
    if body.name is not None:
        cat.name = sanitize_plain_text(body.name)[:50]
    if body.slug is not None and body.slug.strip():
        new_slug = make_slug(body.slug, prefix="cat")
        conflict = (
            await db.execute(select(Category.id).where(Category.slug == new_slug, Category.id != cat.id))
        ).scalar_one_or_none()
        if conflict:
            raise HTTPException(status_code=409, detail="该分类标识(slug)已被占用")
        cat.slug = new_slug
    if body.scope is not None:
        cat.scope = body.scope
    if body.description is not None:
        cat.description = sanitize_plain_text(body.description)[:200] or None
    if body.sort_order is not None:
        cat.sort_order = body.sort_order
    if body.is_active is not None:
        cat.is_active = body.is_active

    await db.commit()
    await db.refresh(cat)
    background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", "/collections"])
    return CategoryOut.model_validate(cat)


@router.delete("/categories/{category_id}")
async def admin_delete_category(
    category_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    cat = (await db.execute(select(Category).where(Category.id == category_id))).scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="分类不存在")
    name = cat.name
    await db.delete(cat)
    await record_audit(
        db,
        actor_id=admin.id,
        action="delete_category",
        target_type="category",
        target_id=category_id,
        detail={"name": name},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", "/collections"])
    return {"message": "分类已删除"}


# ---------- Tags Management ----------

@router.get("/tags", response_model=list[TagOut])
async def admin_list_tags(_admin: User = Depends(admin_dep), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(Tag).order_by(desc(Tag.is_featured), desc(Tag.usage_count), Tag.id.asc()))
    ).scalars().all()
    return [TagOut.model_validate(t) for t in rows]


@router.post("/tags", response_model=TagOut, status_code=status.HTTP_201_CREATED)
async def admin_create_tag(
    body: TagCreateRequest,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    clean = sanitize_plain_text(body.name)[:40]
    if not clean:
        raise HTTPException(status_code=400, detail="标签名不能为空")
    exists = (await db.execute(select(Tag).where(Tag.name == clean))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="标签已存在")

    base_slug = make_slug(clean, prefix="tag")
    slug = base_slug
    idx = 1
    while (await db.execute(select(Tag.id).where(Tag.slug == slug))).scalar_one_or_none():
        idx += 1
        slug = f"{base_slug}-{idx}"

    tag = Tag(name=clean, slug=slug, is_featured=body.is_featured, created_by=admin.id, usage_count=0)
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return TagOut.model_validate(tag)


@router.patch("/tags/{tag_id}", response_model=TagOut)
async def admin_update_tag(
    tag_id: int,
    body: TagUpdateRequest,
    background_tasks: BackgroundTasks,
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    tag = (await db.execute(select(Tag).where(Tag.id == tag_id))).scalar_one_or_none()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    if body.name is not None:
        clean = sanitize_plain_text(body.name)[:40]
        if clean:
            conflict = (await db.execute(select(Tag.id).where(Tag.name == clean, Tag.id != tag.id))).scalar_one_or_none()
            if conflict:
                raise HTTPException(status_code=409, detail="同名标签已存在，请使用合并功能")
            tag.name = clean
    if body.is_featured is not None:
        tag.is_featured = body.is_featured
    await db.commit()
    await db.refresh(tag)
    background_tasks.add_task(revalidate_nuxt_paths, ["/"])
    return TagOut.model_validate(tag)


@router.post("/tags/merge")
async def admin_merge_tags(
    body: TagMergeRequest,
    background_tasks: BackgroundTasks,
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    if body.source_tag_id == body.target_tag_id:
        raise HTTPException(status_code=400, detail="源标签和目标标签不能相同")
    src = (await db.execute(select(Tag).where(Tag.id == body.source_tag_id))).scalar_one_or_none()
    dst = (await db.execute(select(Tag).where(Tag.id == body.target_tag_id))).scalar_one_or_none()
    if not src or not dst:
        raise HTTPException(status_code=404, detail="标签不存在")

    src_links = (await db.execute(select(WorkTag).where(WorkTag.tag_id == src.id))).scalars().all()
    for link in src_links:
        exists = (
            await db.execute(
                select(WorkTag).where(WorkTag.work_id == link.work_id, WorkTag.tag_id == dst.id)
            )
        ).scalar_one_or_none()
        if not exists:
            db.add(WorkTag(work_id=link.work_id, tag_id=dst.id))
        await db.delete(link)
    await db.delete(src)
    await db.flush()
    new_count = (await db.execute(select(func.count(WorkTag.work_id)).where(WorkTag.tag_id == dst.id))).scalar_one()
    dst.usage_count = int(new_count)
    await db.commit()
    background_tasks.add_task(revalidate_nuxt_paths, ["/"])
    return {"message": f"已将「{src.name}」合并至「{dst.name}」"}


@router.delete("/tags/{tag_id}")
async def admin_delete_tag(
    tag_id: int,
    background_tasks: BackgroundTasks,
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    tag = (await db.execute(select(Tag).where(Tag.id == tag_id))).scalar_one_or_none()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    await db.delete(tag)
    await db.commit()
    background_tasks.add_task(revalidate_nuxt_paths, ["/"])
    return {"message": "标签已删除"}


# ---------- Site Settings & Audit Logs ----------

@router.get("/settings")
async def admin_get_settings(_admin: User = Depends(admin_dep), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(SiteSetting))).scalars().all()
    data = {r.key: dict(r.value or {}) for r in rows}
    data["site_info"] = await get_site_info(db)
    data["features"] = await get_feature_flags(db)
    data["review_notifications"] = await get_review_notification_config(db)
    storage_cfg = await get_storage_config(db)
    storage_out = dict(storage_cfg)
    storage_out["qiniu_secret_key_set"] = bool(storage_cfg.get("qiniu_secret_key"))
    storage_out["qiniu_secret_key"] = ""
    data["storage"] = storage_out

    sec_cfg = await get_security_config(db)
    sec_out = dict(sec_cfg)
    sec_out["turnstile_secret_key_set"] = bool(sec_cfg.get("turnstile_secret_key"))
    sec_out["turnstile_secret_key"] = ""
    sec_out["builtin_disposable_count"] = len(BUILTIN_DISPOSABLE_DOMAINS)
    sec_out["common_email_whitelist"] = list(COMMON_EMAIL_WHITELIST)
    data["security"] = sec_out

    if "smtp" in data and data["smtp"].get("password"):
        data["smtp"]["password_set"] = True
        data["smtp"]["password"] = ""
    return data


@router.put("/settings")
async def admin_update_settings(
    body: SiteSettingsUpdateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    updates = {
        "site_info": body.site_info,
        "features": body.features,
        "smtp": body.smtp,
        "review_notifications": body.review_notifications,
        "storage": body.storage,
        "security": body.security,
    }
    for key, val in updates.items():
        if val is None or not isinstance(val, dict):
            continue
        row = (await db.execute(select(SiteSetting).where(SiteSetting.key == key))).scalar_one_or_none()
        merged = dict(row.value or {}) if row else {}

        if key == "smtp":
            new_pw = val.get("password")
            for k, v in val.items():
                if k in ("password", "password_set"):
                    continue
                merged[k] = v
            if new_pw:
                merged["password"] = new_pw
        elif key == "security":
            merged = sanitize_security_config(val, existing=merged)
            if merged["captcha_provider"] == "turnstile" and (
                not merged["turnstile_site_key"] or not merged["turnstile_secret_key"]
            ):
                raise HTTPException(
                    status_code=400,
                    detail="启用 Cloudflare Turnstile 前，请填写完整的 Site Key 与 Secret Key",
                )
        elif key == "storage":
            new_sk = str(val.get("qiniu_secret_key") or "").strip()
            for k, v in val.items():
                if k in ("qiniu_secret_key", "qiniu_secret_key_set"):
                    continue
                merged[k] = v
            if new_sk:
                merged["qiniu_secret_key"] = new_sk
            merged["qiniu_enabled"] = bool(merged.get("qiniu_enabled", False))
            merged["qiniu_access_key"] = str(merged.get("qiniu_access_key") or "").strip()
            merged["qiniu_bucket"] = str(merged.get("qiniu_bucket") or "").strip()
            merged["qiniu_domain"] = normalize_domain(str(merged.get("qiniu_domain") or ""))
            merged["qiniu_upload_host"] = normalize_domain(str(merged.get("qiniu_upload_host") or ""))
            merged["qiniu_key_prefix"] = normalize_key_prefix(str(merged.get("qiniu_key_prefix") or ""))
            merged["qiniu_style_suffix"] = str(merged.get("qiniu_style_suffix") or "").strip()[:80]
            merged["qiniu_region"] = str(merged.get("qiniu_region") or "z0").strip()
        else:
            merged.update(val)
            if key == "site_info" and "home_page_size" in merged:
                try:
                    ps = int(merged["home_page_size"])
                except (TypeError, ValueError):
                    ps = 10
                merged["home_page_size"] = max(1, min(50, ps))
            if key == "site_info" and "summary_max_length" in merged:
                try:
                    sml = int(merged["summary_max_length"])
                except (TypeError, ValueError):
                    sml = 200
                merged["summary_max_length"] = max(20, min(2000, sml))
            if key == "site_info" and "quote_refresh_hours" in merged:
                try:
                    qrh = int(merged["quote_refresh_hours"])
                except (TypeError, ValueError):
                    qrh = 1
                merged["quote_refresh_hours"] = max(1, min(168, qrh))
            if key == "site_info" and "logo_image_url" in merged:
                merged["logo_image_url"] = sanitize_safe_url(str(merged.get("logo_image_url") or "")) or ""
            if key == "site_info" and "favicon_url" in merged:
                merged["favicon_url"] = sanitize_safe_url(str(merged.get("favicon_url") or "")) or ""
            if key == "site_info" and "site_url" in merged:
                clean_site_url = sanitize_safe_url(str(merged.get("site_url") or ""), allow_relative=False, max_len=200)
                merged["site_url"] = (clean_site_url or "").rstrip("/")
            if key == "site_info":
                clear_quote_cache()

        if row:
            row.value = merged
            row.updated_by = admin.id
        else:
            db.add(SiteSetting(key=key, value=merged, updated_by=admin.id))

    await record_audit(
        db,
        actor_id=admin.id,
        action="update_site_settings",
        target_type="site_settings",
        detail={"keys": [k for k, v in updates.items() if v is not None]},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    background_tasks.add_task(revalidate_nuxt_paths, ["/"])
    return {"message": "站点设置已保存"}


@router.post("/settings/test-review-email")
async def admin_test_review_email(
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    result = await send_review_alert_emails(
        db,
        title="测试待审通知稿件",
        kind_label="系统测试",
        author_nickname=admin.nickname,
        is_revision=False,
        force_send=True,
    )
    if not result["recipients"]:
        raise HTTPException(
            status_code=400,
            detail="当前未配置任何接收人（请勾选通知对象，并确保超级管理员邮箱已填写或已选择指定用户）",
        )
    mode_hint = "已通过 SMTP 发出" if result["smtp_used"] else "本地开发模式（未配置 SMTP，已写入后端控制台日志）"
    return {
        "message": f"{mode_hint}，共覆盖 {result['sent']} 个收件邮箱",
        "recipients": result["recipients"],
        "smtp_used": result["smtp_used"],
    }


@router.post("/uploads/logo")
async def admin_upload_logo(
    file: UploadFile = File(...),
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持上传 PNG / JPG / WebP 图片文件")

    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图标文件不能超过 2MB")

    try:
        img = Image.open(BytesIO(raw))
        img = img.convert("RGBA")
        img.thumbnail((256, 256), Image.Resampling.LANCZOS)

        buf = BytesIO()
        img.save(buf, format="WEBP", quality=92, method=4)
        webp_bytes = buf.getvalue()
    except Exception:
        raise HTTPException(status_code=400, detail="无法解析该图片文件，请使用 PNG / JPG / WebP 格式")

    rel_dir, filename = generate_dated_upload_target("branding", "webp")
    return await save_image_dual(db, subdir=rel_dir, filename=filename, data=webp_bytes, content_type="image/webp")


@router.post("/uploads/favicon")
async def admin_upload_favicon(
    file: UploadFile = File(...),
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    fname = (file.filename or "").lower()
    ct = (file.content_type or "").lower()
    if not (ct.startswith("image/") or fname.endswith(".ico")):
        raise HTTPException(status_code=400, detail="仅支持上传 PNG / ICO / JPG / WebP 图标文件")

    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Favicon 文件不能超过 2MB")

    try:
        img = Image.open(BytesIO(raw))
        img = img.convert("RGBA")
        img.thumbnail((128, 128), Image.Resampling.LANCZOS)
        # Center on a crisp 128x128 square transparent canvas for uniform browser tab display
        canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        offset = ((128 - img.width) // 2, (128 - img.height) // 2)
        canvas.paste(img, offset, img)

        buf = BytesIO()
        canvas.save(buf, format="PNG", optimize=True)
        png_bytes = buf.getvalue()
    except Exception:
        raise HTTPException(status_code=400, detail="无法解析该图标文件，请使用 PNG / ICO / JPG / WebP 格式")

    rel_dir, filename = generate_dated_upload_target("branding", "png")
    return await save_image_dual(db, subdir=rel_dir, filename=filename, data=png_bytes, content_type="image/png")


@router.post("/storage/test-qiniu")
async def admin_test_qiniu_storage(
    payload: dict | None = None,
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    stored = await get_storage_config(db)
    cfg = dict(stored)
    if isinstance(payload, dict):
        for k in (
            "qiniu_access_key",
            "qiniu_bucket",
            "qiniu_domain",
            "qiniu_region",
            "qiniu_upload_host",
            "qiniu_key_prefix",
            "qiniu_style_suffix",
        ):
            if k in payload and payload[k] is not None:
                cfg[k] = payload[k]
        if str(payload.get("qiniu_secret_key") or "").strip():
            cfg["qiniu_secret_key"] = str(payload["qiniu_secret_key"]).strip()
    return await test_qiniu_connection(cfg)


@router.post("/storage/sync-qiniu")
async def admin_sync_local_to_qiniu(
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    result = await sync_local_uploads_to_qiniu(db)
    await record_audit(
        db,
        actor_id=admin.id,
        action="sync_qiniu_uploads",
        target_type="storage",
        detail={"total": result["total"], "synced": result["synced"], "failed": result["failed"]},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return result


@router.post("/quotes/test")
async def admin_test_quote_sources(
    payload: dict,
    _admin: User = Depends(admin_dep),
):
    raw_sources = payload.get("sources") if isinstance(payload, dict) else []
    if not isinstance(raw_sources, list) or not raw_sources:
        raise HTTPException(status_code=400, detail="请至少提供一个待测试的接口")
    results = await probe_many_sources([s for s in raw_sources if isinstance(s, dict)])
    return {"results": results}


@router.get("/comments/pending")
async def admin_list_pending_comments(
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Comment, Work.title, Work.work_type)
            .join(Work, Work.id == Comment.work_id)
            .where(Comment.status == CommentStatus.PENDING.value)
            .order_by(desc(Comment.created_at))
            .limit(100)
        )
    ).all()
    return [
        {
            "id": c.id,
            "work_id": c.work_id,
            "work_title": wtitle,
            "work_type": wtype,
            "chapter_id": c.chapter_id,
            "parent_id": c.parent_id,
            "content": c.content,
            "created_at": c.created_at,
            "user": UserBrief.model_validate(c.user),
        }
        for c, wtitle, wtype in rows
    ]


@router.post("/comments/{comment_id}/moderate")
async def admin_moderate_comment(
    comment_id: int,
    body: CommentModerateRequest,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    comment = (await db.execute(select(Comment).where(Comment.id == comment_id))).scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")
    if body.action == "approve":
        comment.status = CommentStatus.VISIBLE.value
    else:
        comment.status = CommentStatus.DELETED.value

    await record_audit(
        db,
        actor_id=admin.id,
        action=f"moderate_comment_{body.action}",
        target_type="comment",
        target_id=comment.id,
        detail={"work_id": comment.work_id, "action": body.action},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"message": "评论已放行展示" if body.action == "approve" else "评论已拦截删除"}


@router.get("/backups")
async def admin_get_backups(
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    cfg = await get_backup_config(db)
    storage_cfg = await get_storage_config(db)
    history_out = []
    for r in cfg.get("history", []):
        if not isinstance(r, dict):
            continue
        item = dict(r)
        fn = str(item.get("filename") or "")
        local_exists = bool(fn and is_valid_backup_filename(fn) and (settings.backup_path / fn).exists())
        item["local_exists"] = local_exists
        history_out.append(item)

    qiniu_creds_ready = bool(
        str(storage_cfg.get("qiniu_access_key") or "").strip()
        and str(storage_cfg.get("qiniu_secret_key") or "").strip()
    )
    return {
        "config": {k: v for k, v in cfg.items() if k != "history"},
        "history": history_out,
        "runtime": {
            "db_engine": "postgresql" if settings.DATABASE_URL.startswith("postgresql") else "sqlite",
            "pg_dump_available": bool(shutil.which("pg_dump")),
            "backup_dir": str(settings.backup_path),
            "qiniu_creds_ready": qiniu_creds_ready,
            "qiniu_default_bucket": str(storage_cfg.get("qiniu_bucket") or "").strip(),
        },
    }


@router.put("/backups/config")
async def admin_update_backup_config(
    payload: dict,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    existing = await get_backup_config(db)
    merged = sanitize_backup_config(payload, existing=existing)

    if merged["target"] in ("qiniu", "both"):
        storage_cfg = await get_storage_config(db)
        ak = str(storage_cfg.get("qiniu_access_key") or "").strip()
        sk = str(storage_cfg.get("qiniu_secret_key") or "").strip()
        bucket = merged["qiniu_backup_bucket"] or str(storage_cfg.get("qiniu_bucket") or "").strip()
        if not (ak and sk and bucket):
            raise HTTPException(
                status_code=400,
                detail="选择七牛云备份前，请先在「存储与图床」填写七牛云 AK / SK，并填写备份空间名（或图床默认空间）",
            )

    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "backup"))).scalar_one_or_none()
    if row:
        row.value = merged
        row.updated_by = admin.id
    else:
        db.add(SiteSetting(key="backup", value=merged, updated_by=admin.id))

    await record_audit(
        db,
        actor_id=admin.id,
        action="update_backup_config",
        target_type="backup",
        detail={
            "enabled": merged["enabled"],
            "target": merged["target"],
            "frequency": merged["schedule_frequency"],
            "time": merged["schedule_time"],
            "retention_count": merged["retention_count"],
        },
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"message": "备份策略已保存", "config": {k: v for k, v in merged.items() if k != "history"}}


@router.post("/backups/run")
async def admin_run_backup_now(
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    rec = await run_website_backup(db, trigger="manual", actor_id=admin.id)
    await record_audit(
        db,
        actor_id=admin.id,
        action="run_manual_backup",
        target_type="backup",
        detail={
            "filename": rec["filename"],
            "size_bytes": rec["size_bytes"],
            "local_saved": rec["local_saved"],
            "qiniu_uploaded": rec["qiniu_uploaded"],
        },
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"message": "网站备份已完成", "record": rec}


@router.get("/backups/{filename}/download")
async def admin_download_backup(
    filename: str,
    _admin: User = Depends(admin_dep),
):
    if not is_valid_backup_filename(filename):
        raise HTTPException(status_code=400, detail="非法的备份文件名")
    file_path = settings.backup_path / filename
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="本机备份文件不存在（可能仅存放在七牛云或已被清理）")
    return FileResponse(
        path=str(file_path),
        media_type="application/gzip",
        filename=filename,
    )


@router.delete("/backups/{filename}")
async def admin_delete_backup(
    filename: str,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    res = await delete_backup_record(db, filename, actor_id=admin.id)
    await record_audit(
        db,
        actor_id=admin.id,
        action="delete_backup",
        target_type="backup",
        detail=res,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"message": "备份已删除", **res}


@router.get("/audit-logs", response_model=PaginatedAuditLogsOut)
async def admin_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    action: str | None = None,
    q: str | None = None,
    _admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AuditLog).outerjoin(User, User.id == AuditLog.actor_id)
    count_stmt = select(func.count(AuditLog.id)).outerjoin(User, User.id == AuditLog.actor_id)

    if action and action.strip():
        act = action.strip()
        stmt = stmt.where(AuditLog.action == act)
        count_stmt = count_stmt.where(AuditLog.action == act)

    if q and q.strip():
        kw = f"%{q.strip()}%"
        cond = or_(
            AuditLog.action.ilike(kw),
            AuditLog.target_type.ilike(kw),
            AuditLog.ip_address.ilike(kw),
            User.nickname.ilike(kw),
            User.email.ilike(kw),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int((await db.execute(count_stmt)).scalar_one())
    rows = (
        await db.execute(
            stmt.order_by(desc(AuditLog.created_at), desc(AuditLog.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    retention_days = await get_audit_retention_days(db)
    return PaginatedAuditLogsOut(
        items=[
            AuditLogOut(
                id=r.id,
                action=r.action,
                target_type=r.target_type,
                target_id=r.target_id,
                detail=r.detail,
                ip_address=r.ip_address,
                actor=UserBrief.model_validate(r.actor) if r.actor else None,
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        retention_days=retention_days,
    )


@router.put("/audit-logs/retention")
async def admin_update_audit_retention(
    body: AuditRetentionUpdateRequest,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "audit"))).scalar_one_or_none()
    val = {"retention_days": int(body.retention_days)}
    if row:
        row.value = val
        row.updated_by = admin.id
    else:
        db.add(SiteSetting(key="audit", value=val, updated_by=admin.id))

    pruned = 0
    if body.retention_days > 0:
        pruned = await prune_audit_logs_older_than(db, body.retention_days)

    await record_audit(
        db,
        actor_id=admin.id,
        action="update_audit_retention",
        target_type="audit_logs",
        detail={"retention_days": body.retention_days, "pruned": pruned},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    label = "永久保存" if body.retention_days == 0 else f"自动保留最近 {body.retention_days} 天"
    msg = f"日志保留策略已更新为：{label}" + (f"（已清理 {pruned} 条过期日志）" if pruned > 0 else "")
    return {"message": msg, "retention_days": body.retention_days, "pruned": pruned}


@router.post("/audit-logs/cleanup")
async def admin_cleanup_audit_logs(
    body: AuditCleanupRequest,
    request: Request,
    admin: User = Depends(admin_dep),
    db: AsyncSession = Depends(get_db),
):
    deleted = await prune_audit_logs_older_than(db, body.older_than_days)
    await record_audit(
        db,
        actor_id=admin.id,
        action="cleanup_audit_logs",
        target_type="audit_logs",
        detail={"older_than_days": body.older_than_days, "deleted": deleted},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"message": f"已清理 {body.older_than_days} 天前的 {deleted} 条历史日志", "deleted": deleted}
