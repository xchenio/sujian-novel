from datetime import datetime, timedelta, timezone
import random
from fastapi import APIRouter, Depends, HTTPException, Query, Request
import httpx
from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user_optional
from app.core.rate_limit import enforce_rate_limit, get_client_ip
from app.db.session import get_db
from app.models import (
    Bookmark,
    Category,
    Chapter,
    ChapterContent,
    Comment,
    Tag,
    User,
    Work,
    WorkContent,
    WorkLike,
    WorkTag,
)
from app.models.enums import CommentStatus, WorkStatus, WorkType
from app.schemas.auth import UserBrief
from app.schemas.community import CommentOut, HomeDataOut, LikeToggleRequest, PublicSiteStatsOut
from app.schemas.work import (
    CategoryOut,
    ChapterReadOut,
    ChapterSummaryOut,
    PaginatedWorksOut,
    TagOut,
    WorkDetailPublicOut,
)
from app.services.anti_abuse import generate_math_captcha, get_public_security_config
from app.services.quote_client import get_cached_quote, probe_quote_source, set_cached_quote
from app.services.storage import get_public_storage_config
from app.services.work_helpers import build_work_cards, get_feature_flags, get_site_info

router = APIRouter(prefix="/public", tags=["Public"])


@router.get("/site")
async def get_public_site_config(db: AsyncSession = Depends(get_db)):
    return {
        "site_info": await get_site_info(db),
        "features": await get_feature_flags(db),
        "storage": await get_public_storage_config(db),
        "security": await get_public_security_config(db),
    }


@router.get("/captcha")
async def get_math_captcha(request: Request):
    ip = get_client_ip(request)
    enforce_rate_limit(f"captcha_gen:{ip}", limit=40, window_seconds=60, detail="获取图形验证码过于频繁，请稍后再试")
    return generate_math_captcha()


@router.get("/sitemap-data")
async def get_sitemap_data(db: AsyncSession = Depends(get_db)):
    """Lightweight feed of all publicly indexable URLs for dynamic sitemap.xml generation."""
    site_info = await get_site_info(db)
    pub_works = (
        await db.execute(
            select(
                Work.id,
                Work.work_type,
                Work.updated_at,
                Work.last_chapter_at,
                Work.published_at,
            )
            .where(Work.status == WorkStatus.PUBLISHED.value)
            .order_by(desc(func.coalesce(Work.last_chapter_at, Work.published_at, Work.updated_at)))
            .limit(5000)
        )
    ).all()

    pub_chapters = (
        await db.execute(
            select(Chapter.id, Chapter.work_id, Chapter.updated_at, Chapter.published_at)
            .join(Work, Work.id == Chapter.work_id)
            .where(
                Work.status == WorkStatus.PUBLISHED.value,
                Chapter.status == WorkStatus.PUBLISHED.value,
            )
            .order_by(desc(func.coalesce(Chapter.published_at, Chapter.updated_at)))
            .limit(10000)
        )
    ).all()

    author_rows = (
        await db.execute(
            select(User.id, func.max(Work.updated_at))
            .join(Work, Work.author_id == User.id)
            .where(User.is_active.is_(True), Work.status == WorkStatus.PUBLISHED.value)
            .group_by(User.id)
            .limit(1000)
        )
    ).all()

    def _iso(dt: datetime | None) -> str | None:
        return dt.isoformat() if dt else None

    return {
        "site_url": (site_info.get("site_url") or "").strip().rstrip("/"),
        "site_name": site_info.get("site_name") or "素笺文学",
        "works": [
            {
                "id": wid,
                "work_type": wtype,
                "lastmod": _iso(last_ch or updated or pub),
            }
            for wid, wtype, updated, last_ch, pub in pub_works
        ],
        "chapters": [
            {
                "id": cid,
                "work_id": wid,
                "lastmod": _iso(updated or pub),
            }
            for cid, wid, updated, pub in pub_chapters
        ],
        "authors": [
            {"id": aid, "lastmod": _iso(last_upd)}
            for aid, last_upd in author_rows
        ],
    }


@router.get("/quote")
async def get_daily_quote(
    force: bool = False,
    exclude: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Fetch a quote cached by `quote_refresh_hours`, or immediately refresh when `force=true`."""
    site_info = await get_site_info(db)
    refresh_hours = max(1, min(168, int(site_info.get("quote_refresh_hours") or 1)))
    ttl_seconds = refresh_hours * 3600

    if not force:
        cached = get_cached_quote(ttl_seconds)
        if cached:
            return {
                "text": cached["text"],
                "source": cached.get("source", ""),
                "provider": cached.get("provider", "cache"),
                "latency_ms": 0,
                "refresh_hours": refresh_hours,
                "cached": True,
            }

    enable_hitokoto = bool(site_info.get("enable_hitokoto", True))
    mode = str(site_info.get("hitokoto_mode") or "priority")
    raw_sources = site_info.get("hitokoto_sources") or []
    enabled_sources = [
        s for s in raw_sources
        if isinstance(s, dict) and s.get("enabled") and str(s.get("url") or "").strip()
    ]

    raw_presets = site_info.get("chronicle_presets") or []
    presets = [str(s).strip() for s in raw_presets if str(s).strip()]
    if not presets:
        presets = ["今日无事，宜泡一盏清茶，读半卷闲书。"]

    if enable_hitokoto and enabled_sources:
        ordered = list(enabled_sources)
        if mode == "random" or force:
            random.shuffle(ordered)
        for src in ordered:
            res = await probe_quote_source(src)
            if res["ok"] and res["text"]:
                payload = {
                    "text": res["text"],
                    "source": res["source"],
                    "provider": res["name"],
                    "latency_ms": res["latency_ms"],
                    "refresh_hours": refresh_hours,
                    "cached": False,
                }
                if not force:
                    set_cached_quote(payload)
                return payload

    pool = [p for p in presets if p != (exclude or "").strip()] or presets
    payload = {
        "text": random.choice(pool),
        "source": "",
        "provider": "preset",
        "latency_ms": 0,
        "refresh_hours": refresh_hours,
        "cached": False,
    }
    if not force:
        set_cached_quote(payload)
    return payload


@router.get("/home", response_model=HomeDataOut)
async def get_home(db: AsyncSession = Depends(get_db)):
    site_info = await get_site_info(db)
    features = await get_feature_flags(db)

    featured_rows = (
        await db.execute(
            select(Work)
            .where(Work.status == WorkStatus.PUBLISHED.value, Work.is_featured.is_(True))
            .order_by(Work.featured_order.asc(), desc(Work.published_at))
            .limit(4)
        )
    ).scalars().all()

    singles_rows = (
        await db.execute(
            select(Work)
            .where(Work.status == WorkStatus.PUBLISHED.value, Work.work_type == WorkType.SINGLE.value)
            .order_by(desc(Work.published_at), desc(Work.id))
            .limit(8)
        )
    ).scalars().all()

    collections_rows = (
        await db.execute(
            select(Work)
            .where(Work.status == WorkStatus.PUBLISHED.value, Work.work_type == WorkType.COLLECTION.value)
            .order_by(desc(func.coalesce(Work.last_chapter_at, Work.published_at)), desc(Work.id))
            .limit(8)
        )
    ).scalars().all()

    categories = (
        await db.execute(
            select(Category)
            .where(Category.is_active.is_(True))
            .order_by(Category.sort_order.asc(), Category.id.asc())
        )
    ).scalars().all()

    tags = (
        await db.execute(
            select(Tag)
            .order_by(desc(Tag.is_featured), desc(Tag.usage_count), Tag.id.asc())
            .limit(18)
        )
    ).scalars().all()

    # Live public site chronicle statistics
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    users_total = (await db.execute(select(func.count(User.id)).where(User.is_active.is_(True)))).scalar_one()
    singles_total = (
        await db.execute(
            select(func.count(Work.id)).where(
                Work.status == WorkStatus.PUBLISHED.value, Work.work_type == WorkType.SINGLE.value
            )
        )
    ).scalar_one()
    collections_total = (
        await db.execute(
            select(func.count(Work.id)).where(
                Work.status == WorkStatus.PUBLISHED.value, Work.work_type == WorkType.COLLECTION.value
            )
        )
    ).scalar_one()
    total_words, views_total, likes_total = (
        await db.execute(
            select(
                func.coalesce(func.sum(Work.word_count), 0),
                func.coalesce(func.sum(Work.view_count), 0),
                func.coalesce(func.sum(Work.like_count), 0),
            ).where(Work.status == WorkStatus.PUBLISHED.value)
        )
    ).one()
    comments_total = (
        await db.execute(select(func.count(Comment.id)).where(Comment.status == CommentStatus.VISIBLE.value))
    ).scalar_one()
    weekly_singles = (
        await db.execute(
            select(func.count(Work.id)).where(
                Work.status == WorkStatus.PUBLISHED.value,
                Work.work_type == WorkType.SINGLE.value,
                Work.published_at >= week_ago,
            )
        )
    ).scalar_one()
    weekly_chapters = (
        await db.execute(
            select(func.count(Chapter.id)).where(
                Chapter.status == WorkStatus.PUBLISHED.value,
                Chapter.published_at >= week_ago,
            )
        )
    ).scalar_one()

    site_stats = PublicSiteStatsOut(
        users_total=int(users_total or 0),
        works_total=int((singles_total or 0) + (collections_total or 0)),
        singles_total=int(singles_total or 0),
        collections_total=int(collections_total or 0),
        total_words=int(total_words or 0),
        views_total=int(views_total or 0),
        likes_total=int(likes_total or 0),
        comments_total=int(comments_total or 0),
        weekly_published=int((weekly_singles or 0) + (weekly_chapters or 0)),
    )

    return HomeDataOut(
        site_info=site_info,
        features=features,
        site_stats=site_stats,
        featured_works=await build_work_cards(db, list(featured_rows)),
        latest_singles=await build_work_cards(db, list(singles_rows)),
        latest_collections=await build_work_cards(db, list(collections_rows)),
        categories=[CategoryOut.model_validate(c) for c in categories],
        featured_tags=[TagOut.model_validate(t) for t in tags],
    )


@router.get("/taxonomy")
async def get_public_taxonomy(db: AsyncSession = Depends(get_db)):
    categories = (
        await db.execute(
            select(Category)
            .where(Category.is_active.is_(True))
            .order_by(Category.sort_order.asc(), Category.id.asc())
        )
    ).scalars().all()
    tags = (
        await db.execute(
            select(Tag)
            .order_by(desc(Tag.is_featured), desc(Tag.usage_count), Tag.id.asc())
            .limit(60)
        )
    ).scalars().all()
    return {
        "categories": [CategoryOut.model_validate(c) for c in categories],
        "tags": [TagOut.model_validate(t) for t in tags],
    }


@router.get("/works", response_model=PaginatedWorksOut)
async def list_public_works(
    work_type: WorkType | None = None,
    category: str | None = None,
    tag: str | None = None,
    q: str | None = None,
    sort: str = Query(default="latest", pattern="^(latest|popular)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Work).where(Work.status == WorkStatus.PUBLISHED.value)

    if work_type:
        stmt = stmt.where(Work.work_type == work_type.value)

    if category:
        cat_row = (await db.execute(select(Category).where(Category.slug == category))).scalar_one_or_none()
        if not cat_row:
            return PaginatedWorksOut(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.where(Work.category_id == cat_row.id)

    if tag:
        tag_row = (await db.execute(select(Tag).where(Tag.slug == tag))).scalar_one_or_none()
        if not tag_row:
            return PaginatedWorksOut(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.join(WorkTag, WorkTag.work_id == Work.id).where(WorkTag.tag_id == tag_row.id)

    if q and q.strip():
        kw = f"%{q.strip()}%"
        stmt = stmt.where(or_(Work.title.ilike(kw), Work.summary.ilike(kw)))

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    if sort == "popular":
        stmt = stmt.order_by(desc(Work.view_count), desc(Work.published_at))
    else:
        stmt = stmt.order_by(
            desc(func.coalesce(Work.last_chapter_at, Work.published_at, Work.created_at)),
            desc(Work.id),
        )

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(stmt)).scalars().all()
    return PaginatedWorksOut(
        items=await build_work_cards(db, list(rows)),
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.get("/works/{work_id}", response_model=WorkDetailPublicOut)
async def get_public_work_detail(
    work_id: int,
    user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    work = (
        await db.execute(
            select(Work).where(Work.id == work_id, Work.status == WorkStatus.PUBLISHED.value)
        )
    ).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在或尚未发布")

    card = (await build_work_cards(db, [work]))[0]
    content_html: str | None = None
    chapters_out: list[ChapterSummaryOut] = []

    if work.work_type == WorkType.SINGLE.value:
        wc = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
        content_html = wc.content_html if wc else ""
    else:
        ch_rows = (
            await db.execute(
                select(Chapter)
                .where(Chapter.work_id == work.id, Chapter.status == WorkStatus.PUBLISHED.value)
                .order_by(Chapter.sort_order.asc(), Chapter.id.asc())
            )
        ).scalars().all()
        chapters_out = [
            ChapterSummaryOut(
                id=c.id,
                work_id=c.work_id,
                title=c.title,
                sort_order=c.sort_order,
                word_count=c.word_count,
                status=c.status,
                published_at=c.published_at,
                updated_at=c.updated_at,
            )
            for c in ch_rows
        ]

    bookmarked = False
    liked = False
    last_chapter_id = None
    if user:
        bm = (
            await db.execute(
                select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.work_id == work.id)
            )
        ).scalar_one_or_none()
        if bm:
            bookmarked = True
            last_chapter_id = bm.last_chapter_id
        lk = (
            await db.execute(
                select(WorkLike).where(WorkLike.user_id == user.id, WorkLike.work_id == work.id)
            )
        ).scalar_one_or_none()
        if lk:
            liked = True

    return WorkDetailPublicOut(
        **card.model_dump(),
        content_html=content_html,
        chapters=chapters_out,
        bookmarked=bookmarked,
        liked=liked,
        last_chapter_id=last_chapter_id,
    )


@router.get("/collections/{work_id}/chapters/{chapter_id}", response_model=ChapterReadOut)
async def read_public_chapter(
    work_id: int,
    chapter_id: int,
    db: AsyncSession = Depends(get_db),
):
    work = (
        await db.execute(
            select(Work).where(
                Work.id == work_id,
                Work.work_type == WorkType.COLLECTION.value,
                Work.status == WorkStatus.PUBLISHED.value,
            )
        )
    ).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品集不存在或尚未发布")

    all_chapters = (
        await db.execute(
            select(Chapter)
            .where(Chapter.work_id == work.id, Chapter.status == WorkStatus.PUBLISHED.value)
            .order_by(Chapter.sort_order.asc(), Chapter.id.asc())
        )
    ).scalars().all()

    idx = next((i for i, c in enumerate(all_chapters) if c.id == chapter_id), None)
    if idx is None:
        raise HTTPException(status_code=404, detail="章节不存在或尚未发布")

    chapter = all_chapters[idx]
    cc = (
        await db.execute(select(ChapterContent).where(ChapterContent.chapter_id == chapter.id))
    ).scalar_one_or_none()

    def _to_summary(ch: Chapter | None) -> ChapterSummaryOut | None:
        if not ch:
            return None
        return ChapterSummaryOut(
            id=ch.id,
            work_id=ch.work_id,
            title=ch.title,
            sort_order=ch.sort_order,
            word_count=ch.word_count,
            status=ch.status,
            published_at=ch.published_at,
            updated_at=ch.updated_at,
        )

    prev_ch = all_chapters[idx - 1] if idx > 0 else None
    next_ch = all_chapters[idx + 1] if idx + 1 < len(all_chapters) else None

    return ChapterReadOut(
        id=chapter.id,
        work_id=work.id,
        work_title=work.title,
        author=UserBrief.model_validate(work.author),
        title=chapter.title,
        sort_order=chapter.sort_order,
        word_count=chapter.word_count,
        content_html=cc.content_html if cc else "",
        published_at=chapter.published_at,
        prev_chapter=_to_summary(prev_ch),
        next_chapter=_to_summary(next_ch),
    )


@router.post("/works/{work_id}/view")
async def record_work_view(work_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    ip = get_client_ip(request)
    enforce_rate_limit(f"view:{ip}", limit=80, window_seconds=60, detail="访问频率过高")
    await db.execute(
        update(Work)
        .where(Work.id == work_id, Work.status == WorkStatus.PUBLISHED.value)
        .values(view_count=Work.view_count + 1)
    )
    await db.commit()
    return {"ok": True}


@router.post("/works/{work_id}/like")
async def toggle_work_like(
    work_id: int,
    request: Request,
    body: LikeToggleRequest | None = None,
    user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    ip = get_client_ip(request)
    enforce_rate_limit(f"like:{ip}", limit=30, window_seconds=60, detail="点赞操作过于频繁")
    work = (
        await db.execute(
            select(Work).where(Work.id == work_id, Work.status == WorkStatus.PUBLISHED.value)
        )
    ).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在或尚未发布")

    if user:
        existing = (
            await db.execute(
                select(WorkLike).where(WorkLike.user_id == user.id, WorkLike.work_id == work.id)
            )
        ).scalar_one_or_none()
        if existing:
            await db.delete(existing)
            work.like_count = max(0, int(work.like_count) - 1)
            liked = False
        else:
            db.add(WorkLike(user_id=user.id, work_id=work.id))
            work.like_count = int(work.like_count) + 1
            liked = True
    else:
        action = body.action if body and body.action else "like"
        if action == "unlike":
            work.like_count = max(0, int(work.like_count) - 1)
            liked = False
        else:
            work.like_count = int(work.like_count) + 1
            liked = True

    await db.commit()
    return {"liked": liked, "like_count": int(work.like_count)}


@router.get("/authors/{author_id}")
async def get_public_author(author_id: int, db: AsyncSession = Depends(get_db)):
    author = (await db.execute(select(User).where(User.id == author_id, User.is_active.is_(True)))).scalar_one_or_none()
    if not author:
        raise HTTPException(status_code=404, detail="作者不存在")

    works = (
        await db.execute(
            select(Work)
            .where(Work.author_id == author.id, Work.status == WorkStatus.PUBLISHED.value)
            .order_by(desc(func.coalesce(Work.last_chapter_at, Work.published_at)))
        )
    ).scalars().all()

    return {
        "author": UserBrief.model_validate(author),
        "works": await build_work_cards(db, list(works)),
    }


@router.get("/comments", response_model=list[CommentOut])
async def list_public_comments(
    work_id: int,
    chapter_id: int | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Comment).where(
        Comment.work_id == work_id,
        Comment.status == CommentStatus.VISIBLE.value,
    )
    if chapter_id is not None:
        stmt = stmt.where(Comment.chapter_id == chapter_id)
    else:
        stmt = stmt.where(Comment.chapter_id.is_(None))

    rows = (await db.execute(stmt.order_by(Comment.created_at.asc()))).scalars().all()

    by_id: dict[int, CommentOut] = {}
    roots: list[CommentOut] = []
    for c in rows:
        item = CommentOut(
            id=c.id,
            work_id=c.work_id,
            chapter_id=c.chapter_id,
            parent_id=c.parent_id,
            content=c.content,
            created_at=c.created_at,
            user=UserBrief.model_validate(c.user),
            reply_to_user=UserBrief.model_validate(c.reply_to_user) if c.reply_to_user else None,
            replies=[],
        )
        by_id[c.id] = item
        if c.parent_id and c.parent_id in by_id:
            by_id[c.parent_id].replies.append(item)
        else:
            roots.append(item)
    return list(reversed(roots))
