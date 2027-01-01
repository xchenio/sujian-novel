from datetime import datetime, timezone
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sanitizer import extract_excerpt, make_slug, sanitize_plain_text
from app.models import (
    Chapter,
    ChapterContent,
    Comment,
    SiteSetting,
    Tag,
    Work,
    WorkContent,
    WorkTag,
)
from app.models.enums import CommentStatus, WorkStatus, WorkType
from app.schemas.auth import UserBrief
from app.schemas.work import CategoryOut, TagOut, WorkCardOut


async def get_feature_flags(db: AsyncSession) -> dict:
    res = await db.execute(select(SiteSetting).where(SiteSetting.key == "features"))
    setting = res.scalar_one_or_none()
    defaults = {
        "allow_registration": True,
        "allow_comments": True,
        "allow_custom_tags": True,
        "show_home_chronicle": True,
        "review_published_body_edit": True,
        "review_published_meta_edit": True,
    }
    if setting and isinstance(setting.value, dict):
        defaults.update(setting.value)
    return defaults


from app.services.quote_client import DEFAULT_HITOKOTO_SOURCES

DEFAULT_CHRONICLE_PRESETS = [
    "今日无事，宜泡一盏清茶，读半卷闲书。",
    "凡是被认真记住的夜晚，都不会真正过去。",
    "好文字不必喧哗，只需留一盏不刺眼的灯。",
    "把未说完的故事，慢慢安放进纸页里。",
    "行至中途，不妨停下来读一段别人的风景。",
    "灯下读几页故事，把喧嚣留在门外。",
]


async def get_site_info(db: AsyncSession) -> dict:
    res = await db.execute(select(SiteSetting).where(SiteSetting.key == "site_info"))
    setting = res.scalar_one_or_none()
    defaults = {
        "site_name": "素笺文学",
        "site_url": "",
        "seo_keywords": "现代文学,原创小说,短篇小说,连载小说,散文集,在线阅读",
        "hero_eyebrow": "MODERN LITERARY SPACE",
        "hero_title": "",
        "tagline": "安静阅读，自由写作",
        "description": "轻量、纯粹的现代小说与文学阅读空间，收录单篇与连载集。",
        "announcement": "",
        "footer_text": "素笺文学 · 安静阅读，自由写作",
        "icp_number": "",
        "public_security_number": "",
        "single_label": "单篇",
        "collection_label": "集",
        "single_description": "独立成篇的短篇小说、散文与随笔，片刻即可读完。",
        "collection_description": "长篇连载、散文集与系列故事合集，适合慢慢翻阅。",
        "launch_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "chronicle_quote": "",
        "enable_hitokoto": True,
        "hitokoto_mode": "priority",
        "quote_refresh_hours": 1,
        "hitokoto_sources": [dict(s) for s in DEFAULT_HITOKOTO_SOURCES],
        "chronicle_presets": list(DEFAULT_CHRONICLE_PRESETS),
        "home_page_size": 10,
        "summary_max_length": 200,
        "logo_type": "text",
        "logo_text": "笺",
        "logo_image_url": "",
        "favicon_url": "",
    }
    if setting and isinstance(setting.value, dict):
        defaults.update(setting.value)
    if not isinstance(defaults.get("chronicle_presets"), list) or len(defaults["chronicle_presets"]) == 0:
        defaults["chronicle_presets"] = list(DEFAULT_CHRONICLE_PRESETS)
    if not isinstance(defaults.get("hitokoto_sources"), list):
        defaults["hitokoto_sources"] = [dict(s) for s in DEFAULT_HITOKOTO_SOURCES]
    return defaults


async def build_work_cards(
    db: AsyncSession,
    works: list[Work],
    include_draft_chapters: bool = False,
) -> list[WorkCardOut]:
    if not works:
        return []
    work_ids = [w.id for w in works]

    # Batch fetch chapter counts for collections
    ch_query = select(Chapter.work_id, func.count(Chapter.id)).where(Chapter.work_id.in_(work_ids))
    if not include_draft_chapters:
        ch_query = ch_query.where(Chapter.status == WorkStatus.PUBLISHED.value)
    ch_query = ch_query.group_by(Chapter.work_id)
    ch_counts = dict((await db.execute(ch_query)).all())

    # Batch fetch latest chapter (id, title) for collections
    collection_ids = [w.id for w in works if w.work_type == WorkType.COLLECTION.value]
    latest_ch_map: dict[int, tuple[int, str]] = {}
    if collection_ids:
        latest_stmt = select(Chapter.work_id, Chapter.id, Chapter.title).where(
            Chapter.work_id.in_(collection_ids)
        )
        if not include_draft_chapters:
            latest_stmt = latest_stmt.where(Chapter.status == WorkStatus.PUBLISHED.value)
        latest_stmt = latest_stmt.order_by(
            Chapter.work_id.asc(),
            desc(func.coalesce(Chapter.published_at, Chapter.updated_at)),
            desc(Chapter.sort_order),
            desc(Chapter.id),
        )
        for wid, cid, ctitle in (await db.execute(latest_stmt)).all():
            if wid not in latest_ch_map:
                latest_ch_map[wid] = (cid, ctitle)

    # Batch fetch pending revision flags for works (singles & collections)
    rev_rows = (
        await db.execute(
            select(WorkContent.work_id, WorkContent.has_pending_revision).where(
                WorkContent.work_id.in_(work_ids)
            )
        )
    ).all()
    rev_map = {wid: bool(flag) for wid, flag in rev_rows}

    # Batch fetch visible comment counts for works
    cm_rows = (
        await db.execute(
            select(Comment.work_id, func.count(Comment.id))
            .where(
                Comment.work_id.in_(work_ids),
                Comment.status == CommentStatus.VISIBLE.value,
            )
            .group_by(Comment.work_id)
        )
    ).all()
    cm_counts = {wid: int(cnt) for wid, cnt in cm_rows}

    # Batch fetch body excerpts ONLY for singles that have no manual summary
    single_excerpt_ids = [
        w.id for w in works
        if w.work_type == WorkType.SINGLE.value and not (w.summary or "").strip()
    ]
    excerpt_map: dict[int, str] = {}
    if single_excerpt_ids:
        wc_col = WorkContent.draft_content_html if include_draft_chapters else WorkContent.content_html
        wc_rows = (
            await db.execute(
                select(WorkContent.work_id, wc_col).where(WorkContent.work_id.in_(single_excerpt_ids))
            )
        ).all()
        for wid, body_html in wc_rows:
            ex = extract_excerpt(body_html or "", max_chars=240)
            if ex:
                excerpt_map[wid] = ex

    result: list[WorkCardOut] = []
    for w in works:
        latest_ch = latest_ch_map.get(w.id)
        result.append(
            WorkCardOut(
                id=w.id,
                work_type=w.work_type,
                title=w.title,
                summary=w.summary,
                excerpt=excerpt_map.get(w.id),
                cover_url=w.cover_url,
                status=w.status,
                serial_status=w.serial_status,
                word_count=w.word_count,
                view_count=w.view_count,
                like_count=w.like_count,
                comment_count=cm_counts.get(w.id, 0),
                is_featured=w.is_featured,
                featured_order=w.featured_order,
                published_at=w.published_at,
                last_chapter_at=w.last_chapter_at,
                created_at=w.created_at,
                updated_at=w.updated_at,
                author=UserBrief.model_validate(w.author),
                category=CategoryOut.model_validate(w.category) if w.category else None,
                tags=[TagOut.model_validate(t) for t in (w.tags or [])],
                chapter_count=int(ch_counts.get(w.id, 0)),
                latest_chapter_id=latest_ch[0] if latest_ch else None,
                latest_chapter_title=latest_ch[1] if latest_ch else None,
                has_pending_revision=rev_map.get(w.id, False),
            )
        )
    return result


async def sync_work_tags(
    db: AsyncSession,
    work: Work,
    *,
    tag_ids: list[int] | None,
    tag_names: list[str] | None,
    creator_id: int,
    allow_create: bool = True,
) -> None:
    resolved_tags: dict[int, Tag] = {}

    if tag_ids:
        rows = (await db.execute(select(Tag).where(Tag.id.in_(tag_ids)))).scalars().all()
        for t in rows:
            resolved_tags[t.id] = t

    if tag_names:
        for raw_name in tag_names:
            clean = sanitize_plain_text(raw_name).strip()
            if not clean or len(clean) > 40:
                continue
            existing = (await db.execute(select(Tag).where(Tag.name == clean))).scalar_one_or_none()
            if existing:
                resolved_tags[existing.id] = existing
            elif allow_create:
                base_slug = make_slug(clean, prefix="tag")
                slug = base_slug
                suffix = 1
                while (await db.execute(select(Tag.id).where(Tag.slug == slug))).scalar_one_or_none():
                    suffix += 1
                    slug = f"{base_slug}-{suffix}"
                new_tag = Tag(name=clean, slug=slug, is_featured=False, created_by=creator_id, usage_count=0)
                db.add(new_tag)
                await db.flush()
                resolved_tags[new_tag.id] = new_tag

    # Limit to max 8 tags per work to keep UI clean
    new_tag_ids = set(list(resolved_tags.keys())[:8])

    old_rows = (await db.execute(select(WorkTag.tag_id).where(WorkTag.work_id == work.id))).scalars().all()
    old_tag_ids = set(old_rows)

    to_remove = old_tag_ids - new_tag_ids
    to_add = new_tag_ids - old_tag_ids

    if to_remove:
        for tid in to_remove:
            wt = (
                await db.execute(
                    select(WorkTag).where(WorkTag.work_id == work.id, WorkTag.tag_id == tid)
                )
            ).scalar_one_or_none()
            if wt:
                await db.delete(wt)
            tag_obj = (await db.execute(select(Tag).where(Tag.id == tid))).scalar_one_or_none()
            if tag_obj and tag_obj.usage_count > 0:
                tag_obj.usage_count -= 1

    if to_add:
        for tid in to_add:
            db.add(WorkTag(work_id=work.id, tag_id=tid))
            tag_obj = resolved_tags.get(tid) or (
                await db.execute(select(Tag).where(Tag.id == tid))
            ).scalar_one_or_none()
            if tag_obj:
                tag_obj.usage_count += 1


async def refresh_collection_stats(db: AsyncSession, work: Work) -> None:
    if work.work_type != WorkType.COLLECTION.value:
        return
    # Flush pending ORM updates (e.g. newly published chapter status & word_count) before aggregating
    await db.flush()
    total_words, latest_pub = (
        await db.execute(
            select(
                func.coalesce(func.sum(Chapter.word_count), 0),
                func.max(Chapter.published_at),
            ).where(
                Chapter.work_id == work.id,
                Chapter.status == WorkStatus.PUBLISHED.value,
            )
        )
    ).one()
    work.word_count = int(total_words or 0)
    if latest_pub:
        work.last_chapter_at = latest_pub
        if work.status == WorkStatus.PUBLISHED.value and not work.published_at:
            work.published_at = latest_pub
    work.updated_at = datetime.now(timezone.utc)
