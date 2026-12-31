from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from PIL import Image
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache_hook import revalidate_nuxt_paths
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.core.sanitizer import count_words, make_slug, sanitize_html, sanitize_plain_text, sanitize_safe_url
from app.db.session import get_db
from app.models import (
    Category,
    Chapter,
    ChapterContent,
    FeaturedAuthorApplication,
    ReviewRecord,
    Tag,
    User,
    Work,
    WorkContent,
)
from app.models.enums import (
    CategoryScope,
    EDITOR_ROLES,
    EXEMPT_REVIEW_ROLES,
    FeaturedApplicationStatus,
    SerialStatus,
    UserRole,
    WorkStatus,
    WorkType,
)
from app.schemas.auth import UserBrief
from app.schemas.community import FeaturedApplicationCreateRequest, ReviewRecordOut, TagCreateRequest
from app.schemas.work import (
    ChapterCreateRequest,
    ChapterDraftSaveRequest,
    ChapterReorderRequest,
    ChapterSummaryOut,
    SingleDraftSaveRequest,
    StudioChapterDetailOut,
    StudioWorkDetailOut,
    SubmitResultOut,
    TagOut,
    WorkCardOut,
    WorkCreateRequest,
    WorkUpdateRequest,
)
from app.services.email import notify_featured_application_background, notify_reviewers_background
from app.services.storage import generate_dated_upload_target, save_image_dual
from app.services.work_helpers import (
    build_work_cards,
    get_feature_flags,
    get_site_info,
    refresh_collection_stats,
    sync_work_tags,
)

router = APIRouter(prefix="/studio", tags=["Studio"])


async def _get_owned_work(db: AsyncSession, work_id: int, user: User) -> Work:
    work = (await db.execute(select(Work).where(Work.id == work_id))).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")
    if work.author_id != user.id and UserRole(user.role) != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="无权操作他人的作品")
    return work


async def _validate_category(db: AsyncSession, category_id: int | None, work_type: str) -> Category | None:
    if category_id is None:
        return None
    cat = (
        await db.execute(
            select(Category).where(Category.id == category_id, Category.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=400, detail="所选分类不存在或已停用")
    if cat.scope != CategoryScope.BOTH.value and cat.scope != work_type:
        raise HTTPException(status_code=400, detail="所选分类不适用于当前作品类型")
    return cat


@router.get("/works", response_model=list[WorkCardOut])
async def list_my_works(
    work_type: WorkType | None = None,
    work_status: WorkStatus | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Work).where(Work.author_id == user.id)
    if work_type:
        stmt = stmt.where(Work.work_type == work_type.value)
    if work_status:
        stmt = stmt.where(Work.status == work_status.value)
    rows = (await db.execute(stmt.order_by(desc(Work.updated_at), desc(Work.id)))).scalars().all()
    return await build_work_cards(db, list(rows), include_draft_chapters=True)


@router.post("/works", response_model=StudioWorkDetailOut, status_code=status.HTTP_201_CREATED)
async def create_work(
    body: WorkCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _validate_category(db, body.category_id, body.work_type.value)
    clean_title = sanitize_plain_text(body.title)[:200]
    if not clean_title:
        raise HTTPException(status_code=400, detail="标题不能为空")
    clean_summary = sanitize_plain_text(body.summary or "")[:2000] or None

    clean_html = sanitize_html(body.content_html) if body.work_type == WorkType.SINGLE else ""
    words = count_words(clean_html) if body.work_type == WorkType.SINGLE else 0

    work = Work(
        work_type=body.work_type.value,
        author_id=user.id,
        category_id=body.category_id,
        title=clean_title,
        summary=clean_summary,
        cover_url=sanitize_safe_url(body.cover_url),
        status=WorkStatus.DRAFT.value,
        serial_status=(
            (body.serial_status.value if body.serial_status else SerialStatus.ONGOING.value)
            if body.work_type == WorkType.COLLECTION
            else None
        ),
        word_count=words,
    )
    db.add(work)
    await db.flush()

    if body.work_type == WorkType.SINGLE:
        db.add(
            WorkContent(
                work_id=work.id,
                content_html="",
                draft_title=clean_title,
                draft_summary=clean_summary,
                draft_content_html=clean_html,
                has_pending_revision=False,
            )
        )

    flags = await get_feature_flags(db)
    allow_custom_tags = bool(flags.get("allow_custom_tags", True)) or UserRole(user.role) in EDITOR_ROLES
    await sync_work_tags(
        db,
        work,
        tag_ids=body.tag_ids,
        tag_names=body.tag_names,
        creator_id=user.id,
        allow_create=allow_custom_tags,
    )
    await db.commit()
    return await get_studio_work(work.id, user, db)


@router.get("/works/{work_id}", response_model=StudioWorkDetailOut)
async def get_studio_work(
    work_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = await _get_owned_work(db, work_id, user)
    # Re-fetch with relationships loaded fresh (bypassing identity-map stale relationship cache)
    work = (
        await db.execute(
            select(Work).where(Work.id == work.id).execution_options(populate_existing=True)
        )
    ).scalar_one()
    card = (await build_work_cards(db, [work], include_draft_chapters=True))[0]

    content_html = ""
    draft_title = work.title
    draft_summary = work.summary
    draft_cover_url = work.cover_url
    draft_tag_names = [t.name for t in (work.tags or [])]
    draft_content_html = ""
    chapters_out: list[ChapterSummaryOut] = []

    wc = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
    if wc:
        content_html = wc.content_html
        if wc.draft_title:
            draft_title = wc.draft_title
        if wc.draft_summary is not None:
            draft_summary = wc.draft_summary
        if wc.draft_cover_url:
            draft_cover_url = wc.draft_cover_url
        if isinstance(wc.draft_tag_names, list):
            draft_tag_names = [str(t) for t in wc.draft_tag_names]
        draft_content_html = wc.draft_content_html

    if work.work_type == WorkType.COLLECTION.value:
        ch_rows = (
            await db.execute(
                select(Chapter)
                .where(Chapter.work_id == work.id)
                .order_by(Chapter.sort_order.asc(), Chapter.id.asc())
            )
        ).scalars().all()
        ch_ids = [c.id for c in ch_rows]
        rev_map: dict[int, bool] = {}
        if ch_ids:
            rev_rows = (
                await db.execute(
                    select(ChapterContent.chapter_id, ChapterContent.has_pending_revision).where(
                        ChapterContent.chapter_id.in_(ch_ids)
                    )
                )
            ).all()
            rev_map = {cid: bool(flag) for cid, flag in rev_rows}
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
                has_pending_revision=rev_map.get(c.id, False),
            )
            for c in ch_rows
        ]

    return StudioWorkDetailOut(
        **card.model_dump(),
        content_html=content_html,
        draft_title=draft_title,
        draft_summary=draft_summary,
        draft_cover_url=draft_cover_url,
        draft_tag_names=draft_tag_names,
        draft_content_html=draft_content_html,
        chapters=chapters_out,
    )


@router.patch("/works/{work_id}", response_model=StudioWorkDetailOut)
async def update_work_meta(
    work_id: int,
    body: WorkUpdateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = await _get_owned_work(db, work_id, user)
    flags = await get_feature_flags(db)
    is_exempt = UserRole(user.role) in EXEMPT_REVIEW_ROLES
    review_meta = bool(flags.get("review_published_meta_edit", True))

    # Category (single & collection) and serial_status (collection) are ALWAYS exempt from review
    exempt_field_changed = False
    if body.clear_category:
        if work.category_id is not None:
            exempt_field_changed = True
        work.category_id = None
    elif body.category_id is not None:
        await _validate_category(db, body.category_id, work.work_type)
        if work.category_id != body.category_id:
            exempt_field_changed = True
        work.category_id = body.category_id

    if body.serial_status is not None and work.work_type == WorkType.COLLECTION.value:
        if work.serial_status != body.serial_status.value:
            exempt_field_changed = True
        work.serial_status = body.serial_status.value

    new_title = None
    if body.title is not None:
        new_title = sanitize_plain_text(body.title)[:200]
        if not new_title:
            raise HTTPException(status_code=400, detail="标题不能为空")
    new_summary = sanitize_plain_text(body.summary)[:2000] if body.summary is not None else None
    new_cover = sanitize_safe_url(body.cover_url) if body.cover_url is not None else None
    new_tag_names = (
        [sanitize_plain_text(t).strip()[:40] for t in body.tag_names if sanitize_plain_text(t).strip()]
        if body.tag_names is not None
        else None
    )

    live_tag_names = [t.name for t in (work.tags or [])]
    meta_changed = (
        (new_title is not None and new_title != work.title)
        or (new_summary is not None and (new_summary or "") != (work.summary or ""))
        or (body.cover_url is not None and (new_cover or "") != (work.cover_url or ""))
        or (new_tag_names is not None and sorted(set(new_tag_names)) != sorted(set(live_tag_names)))
    )

    now = datetime.now(timezone.utc)
    notice = "作品信息已保存"

    eff_title = new_title or work.title
    eff_summary = (new_summary if new_summary is not None else (work.summary or "")).strip()
    eff_cover = new_cover if body.cover_url is not None else work.cover_url

    if work.status == WorkStatus.PUBLISHED.value:
        if not work.category_id:
            raise HTTPException(status_code=400, detail="已发布作品分类不能为空")
        if not (eff_cover or "").strip():
            raise HTTPException(status_code=400, detail="已发布作品封面图不能为空")
        if work.work_type == WorkType.COLLECTION.value and not eff_summary:
            raise HTTPException(status_code=400, detail="已发布作品集简介不能为空")
        site_info = await get_site_info(db)
        max_len = int(site_info.get("summary_max_length") or 200)
        if len(eff_summary) > max_len:
            raise HTTPException(status_code=400, detail=f"作品简介不能超过 {max_len} 字")

    if work.status == WorkStatus.PUBLISHED.value and not is_exempt and review_meta and meta_changed:
        eff_tags = new_tag_names if new_tag_names is not None else live_tag_names

        wc = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
        already_same_pending = bool(
            wc
            and wc.has_pending_revision
            and (wc.draft_title or work.title) == eff_title
            and (wc.draft_summary or "") == eff_summary
            and (wc.draft_cover_url or work.cover_url or "") == (eff_cover or "")
            and sorted(set(wc.draft_tag_names or live_tag_names)) == sorted(set(eff_tags))
        )
        if not wc:
            wc = WorkContent(work_id=work.id, content_html="", draft_content_html="")
            db.add(wc)
        wc.draft_title = eff_title
        wc.draft_summary = eff_summary
        wc.draft_cover_url = eff_cover
        wc.draft_tag_names = eff_tags
        wc.has_pending_revision = True
        if not already_same_pending:
            wc.updated_at = now
        work.updated_at = now
        await db.commit()

        if not already_same_pending:
            background_tasks.add_task(
                notify_reviewers_background,
                title=wc.draft_title or work.title,
                kind_label="作品集信息" if work.work_type == WorkType.COLLECTION.value else "单篇信息",
                author_nickname=user.nickname,
                is_revision=True,
            )
        if exempt_field_changed:
            background_tasks.add_task(revalidate_nuxt_paths, ["/", f"/collections/{work.id}", f"/singles/{work.id}"])
            notice = (
                "分类/连载状态已免审即时生效（原有信息修订仍在等待编辑审核）"
                if already_same_pending
                else "分类/连载状态已免审即时生效；名称/简介/封面/标签改动已提交编辑审核，审核期间线上保持原版"
            )
        else:
            notice = (
                "修订稿件已在审核队列中，请耐心等待编辑审核"
                if already_same_pending
                else "名称/简介/封面/标签改动已提交编辑审核，审核通过前线上保持原版"
            )
    else:
        if new_title is not None:
            work.title = new_title
        if new_summary is not None:
            work.summary = new_summary or None
        if body.cover_url is not None:
            work.cover_url = new_cover
        if body.tag_ids is not None or body.tag_names is not None:
            allow_custom_tags = bool(flags.get("allow_custom_tags", True)) or UserRole(user.role) in EDITOR_ROLES
            await sync_work_tags(
                db,
                work,
                tag_ids=body.tag_ids,
                tag_names=body.tag_names,
                creator_id=user.id,
                allow_create=allow_custom_tags,
            )
        if work.work_type == WorkType.COLLECTION.value:
            wc_old = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
            if wc_old and wc_old.has_pending_revision:
                wc_old.has_pending_revision = False
                wc_old.draft_title = None
                wc_old.draft_summary = None
                wc_old.draft_cover_url = None
                wc_old.draft_tag_names = None
        work.updated_at = now
        await db.commit()
        if work.status == WorkStatus.PUBLISHED.value:
            background_tasks.add_task(revalidate_nuxt_paths, ["/", f"/collections/{work.id}", f"/singles/{work.id}"])
            notice = "分类/连载状态已即时生效（免审核）" if (exempt_field_changed and not meta_changed) else "作品信息已更新上线"

    detail = await get_studio_work(work.id, user, db)
    detail.notice = notice
    return detail


@router.put("/works/{work_id}/draft", response_model=StudioWorkDetailOut)
async def save_single_draft(
    work_id: int,
    body: SingleDraftSaveRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Save single-article draft (supports manual save & periodic auto-save). Category updates apply immediately."""
    work = await _get_owned_work(db, work_id, user)
    if work.work_type != WorkType.SINGLE.value:
        raise HTTPException(status_code=400, detail="仅单篇作品支持此草稿保存接口")

    wc = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
    if not wc:
        wc = WorkContent(work_id=work.id)
        db.add(wc)

    clean_html = sanitize_html(body.content_html)
    wc.draft_content_html = clean_html

    clean_title = sanitize_plain_text(body.title)[:200] if body.title is not None else None
    clean_summary = sanitize_plain_text(body.summary)[:2000] if body.summary is not None else None
    clean_cover = sanitize_safe_url(body.cover_url) if body.cover_url is not None else None
    clean_tag_names = (
        [sanitize_plain_text(t).strip()[:40] for t in body.tag_names if sanitize_plain_text(t).strip()]
        if body.tag_names is not None
        else None
    )

    if clean_title:
        wc.draft_title = clean_title
    if body.summary is not None:
        wc.draft_summary = clean_summary
    if body.cover_url is not None:
        wc.draft_cover_url = clean_cover
    if clean_tag_names is not None:
        wc.draft_tag_names = clean_tag_names

    # Category change on single is ALWAYS exempt from review and applies immediately
    cat_changed = False
    if body.clear_category:
        if work.category_id is not None:
            cat_changed = True
        work.category_id = None
    elif body.category_id is not None:
        await _validate_category(db, body.category_id, work.work_type)
        if work.category_id != body.category_id:
            cat_changed = True
        work.category_id = body.category_id

    # If not published yet, sync directly on work record too; if published, keep live cover/tags/title/summary isolated in draft until submit
    if work.status != WorkStatus.PUBLISHED.value:
        if clean_title:
            work.title = clean_title
        if body.summary is not None:
            work.summary = clean_summary or None
        if body.cover_url is not None:
            work.cover_url = clean_cover
        work.word_count = count_words(clean_html)
        if body.tag_ids is not None or body.tag_names is not None:
            flags = await get_feature_flags(db)
            allow_custom_tags = bool(flags.get("allow_custom_tags", True)) or UserRole(user.role) in EDITOR_ROLES
            await sync_work_tags(
                db,
                work,
                tag_ids=body.tag_ids,
                tag_names=body.tag_names,
                creator_id=user.id,
                allow_create=allow_custom_tags,
            )

    now = datetime.now(timezone.utc)
    wc.updated_at = now
    work.updated_at = now
    await db.commit()
    if work.status == WorkStatus.PUBLISHED.value and cat_changed:
        background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", f"/singles/{work.id}"])
    return await get_studio_work(work.id, user, db)


async def _ensure_publish_requirements(
    db: AsyncSession,
    work: Work,
    summary_override: str | None = None,
    cover_override: str | None = None,
) -> None:
    """Enforce mandatory category, cover, and summary (non-empty & within limit) ONLY on submit/publish."""
    if not work.category_id:
        raise HTTPException(status_code=400, detail="投稿发布前请先选择作品分类（保存草稿不受限制）")
    effective_cover = cover_override if cover_override is not None else work.cover_url
    if not (effective_cover or "").strip():
        raise HTTPException(status_code=400, detail="投稿发布前请先上传作品封面图（保存草稿不受限制）")
    site_info = await get_site_info(db)
    max_len = int(site_info.get("summary_max_length") or 200)
    summary_text = (summary_override if summary_override is not None else (work.summary or "")).strip()
    if work.work_type == WorkType.COLLECTION.value and not summary_text:
        raise HTTPException(status_code=400, detail="投稿发布前请先填写作品集简介（保存草稿不受限制）")
    if len(summary_text) > max_len:
        raise HTTPException(
            status_code=400,
            detail=f"作品简介不能超过 {max_len} 字（当前 {len(summary_text)} 字），请精简后再提交",
        )


@router.post("/works/{work_id}/submit", response_model=SubmitResultOut)
async def submit_work(
    work_id: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = await _get_owned_work(db, work_id, user)
    wc_check = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
    summary_to_check = (
        wc_check.draft_summary if (wc_check and wc_check.draft_summary is not None) else work.summary
    )
    cover_to_check = (
        wc_check.draft_cover_url if (wc_check and wc_check.draft_cover_url is not None) else work.cover_url
    )
    await _ensure_publish_requirements(db, work, summary_to_check, cover_to_check)
    now = datetime.now(timezone.utc)
    is_exempt = UserRole(user.role) in EXEMPT_REVIEW_ROLES
    flags = await get_feature_flags(db)
    review_body = bool(flags.get("review_published_body_edit", True))
    review_meta = bool(flags.get("review_published_meta_edit", True))
    allow_custom_tags = bool(flags.get("allow_custom_tags", True)) or UserRole(user.role) in EDITOR_ROLES

    if work.work_type == WorkType.SINGLE.value:
        wc = wc_check
        draft_html = (wc.draft_content_html if wc else "").strip()
        if not draft_html or count_words(draft_html) == 0:
            raise HTTPException(status_code=400, detail="正文不能为空，请先编写内容再发布")

        async def _apply_single_live():
            if wc.draft_title:
                work.title = wc.draft_title
            if wc.draft_summary is not None:
                work.summary = wc.draft_summary or None
            if wc.draft_cover_url:
                work.cover_url = wc.draft_cover_url
            if isinstance(wc.draft_tag_names, list):
                await sync_work_tags(
                    db,
                    work,
                    tag_ids=None,
                    tag_names=wc.draft_tag_names,
                    creator_id=user.id,
                    allow_create=allow_custom_tags,
                )
            wc.content_html = draft_html
            wc.has_pending_revision = False
            wc.draft_cover_url = None
            wc.draft_tag_names = None
            work.word_count = count_words(draft_html)
            work.status = WorkStatus.PUBLISHED.value
            if not work.published_at:
                work.published_at = now
            work.updated_at = now

        if is_exempt:
            await _apply_single_live()
            await db.commit()
            background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", f"/singles/{work.id}"])
            return SubmitResultOut(
                id=work.id,
                status=WorkStatus.PUBLISHED,
                published_directly=True,
                has_pending_revision=False,
                message="作品已免审直接发布上线",
            )

        if work.status == WorkStatus.PUBLISHED.value:
            live_tags = sorted(t.name for t in (work.tags or []))
            draft_tags = sorted(set(wc.draft_tag_names)) if isinstance(wc.draft_tag_names, list) else live_tags
            body_changed = (
                (wc.draft_title or work.title) != work.title
                or draft_html != (wc.content_html or "").strip()
            )
            meta_changed = (
                ((wc.draft_summary if wc.draft_summary is not None else (work.summary or "")) != (work.summary or ""))
                or ((wc.draft_cover_url or work.cover_url or "") != (work.cover_url or ""))
                or (draft_tags != live_tags)
            )
            needs_review = (body_changed and review_body) or (meta_changed and review_meta)

            if not needs_review:
                await _apply_single_live()
                await db.commit()
                background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", f"/singles/{work.id}"])
                return SubmitResultOut(
                    id=work.id,
                    status=WorkStatus.PUBLISHED,
                    published_directly=True,
                    has_pending_revision=False,
                    message="修改已免审即时更新上线",
                )

            wc.has_pending_revision = True
            work.updated_at = now
            await db.commit()
            background_tasks.add_task(
                notify_reviewers_background,
                title=wc.draft_title or work.title,
                kind_label="单篇",
                author_nickname=user.nickname,
                is_revision=True,
            )
            return SubmitResultOut(
                id=work.id,
                status=WorkStatus.PUBLISHED,
                published_directly=False,
                has_pending_revision=True,
                message="修改版已提交编辑审核，审核期间原已发布版本保持可见",
            )
        else:
            if wc.draft_title:
                work.title = wc.draft_title
            if wc.draft_summary is not None:
                work.summary = wc.draft_summary or None
            if wc.draft_cover_url:
                work.cover_url = wc.draft_cover_url
            work.word_count = count_words(draft_html)
            work.status = WorkStatus.PENDING_REVIEW.value
            work.updated_at = now
            await db.commit()
            background_tasks.add_task(
                notify_reviewers_background,
                title=work.title,
                kind_label="单篇",
                author_nickname=user.nickname,
                is_revision=False,
            )
            return SubmitResultOut(
                id=work.id,
                status=WorkStatus.PENDING_REVIEW,
                published_directly=False,
                has_pending_revision=False,
                message="稿件已提交审核，请耐心等待编辑审核",
            )

    else:
        # Collection submission
        if is_exempt:
            work.status = WorkStatus.PUBLISHED.value
            if not work.published_at:
                work.published_at = now
            work.updated_at = now
            await refresh_collection_stats(db, work)
            await db.commit()
            background_tasks.add_task(revalidate_nuxt_paths, ["/", "/collections", f"/collections/{work.id}"])
            return SubmitResultOut(
                id=work.id,
                status=WorkStatus.PUBLISHED,
                published_directly=True,
                message="作品集已免审直接发布上线",
            )
        else:
            if work.status == WorkStatus.PUBLISHED.value:
                return SubmitResultOut(
                    id=work.id,
                    status=WorkStatus.PUBLISHED,
                    published_directly=False,
                    message="该作品集已上线，请为各章节单独提交审核",
                )
            work.status = WorkStatus.PENDING_REVIEW.value
            work.updated_at = now
            await db.commit()
            background_tasks.add_task(
                notify_reviewers_background,
                title=work.title,
                kind_label="作品集",
                author_nickname=user.nickname,
                is_revision=False,
            )
            return SubmitResultOut(
                id=work.id,
                status=WorkStatus.PENDING_REVIEW,
                published_directly=False,
                message="作品集已提交编辑审核",
            )


@router.delete("/works/{work_id}")
async def delete_work(
    work_id: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = await _get_owned_work(db, work_id, user)
    was_published = work.status == WorkStatus.PUBLISHED.value
    # Decrement tag counts
    for tag in list(work.tags or []):
        if tag.usage_count > 0:
            tag.usage_count -= 1
    await db.delete(work)
    await db.commit()
    if was_published:
        background_tasks.add_task(revalidate_nuxt_paths, ["/", "/singles", "/collections"])
    return {"message": "作品已删除"}


# ---------- Chapters (for Collections) ----------

@router.post("/works/{work_id}/chapters", response_model=StudioChapterDetailOut, status_code=status.HTTP_201_CREATED)
async def create_chapter(
    work_id: int,
    body: ChapterCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = await _get_owned_work(db, work_id, user)
    if work.work_type != WorkType.COLLECTION.value:
        raise HTTPException(status_code=400, detail="仅「集」类型作品可以添加章节")

    clean_title = sanitize_plain_text(body.title)[:200]
    if not clean_title:
        raise HTTPException(status_code=400, detail="章节标题不能为空")
    clean_html = sanitize_html(body.content_html)

    max_order = (
        await db.execute(select(func.coalesce(func.max(Chapter.sort_order), 0)).where(Chapter.work_id == work.id))
    ).scalar_one()

    ch = Chapter(
        work_id=work.id,
        title=clean_title,
        sort_order=int(max_order) + 1,
        word_count=count_words(clean_html),
        status=WorkStatus.DRAFT.value,
    )
    db.add(ch)
    await db.flush()
    db.add(
        ChapterContent(
            chapter_id=ch.id,
            content_html="",
            draft_title=clean_title,
            draft_content_html=clean_html,
            has_pending_revision=False,
        )
    )
    await db.commit()
    return await get_studio_chapter(ch.id, user, db)


@router.get("/chapters/{chapter_id}", response_model=StudioChapterDetailOut)
async def get_studio_chapter(
    chapter_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ch = (await db.execute(select(Chapter).where(Chapter.id == chapter_id))).scalar_one_or_none()
    if not ch:
        raise HTTPException(status_code=404, detail="章节不存在")
    await _get_owned_work(db, ch.work_id, user)

    cc = (await db.execute(select(ChapterContent).where(ChapterContent.chapter_id == ch.id))).scalar_one_or_none()
    return StudioChapterDetailOut(
        id=ch.id,
        work_id=ch.work_id,
        title=ch.title,
        sort_order=ch.sort_order,
        word_count=ch.word_count,
        status=ch.status,
        published_at=ch.published_at,
        updated_at=ch.updated_at,
        has_pending_revision=bool(cc.has_pending_revision) if cc else False,
        content_html=cc.content_html if cc else "",
        draft_title=(cc.draft_title if cc and cc.draft_title else ch.title),
        draft_content_html=cc.draft_content_html if cc else "",
    )


@router.put("/chapters/{chapter_id}/draft", response_model=StudioChapterDetailOut)
async def save_chapter_draft(
    chapter_id: int,
    body: ChapterDraftSaveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ch = (await db.execute(select(Chapter).where(Chapter.id == chapter_id))).scalar_one_or_none()
    if not ch:
        raise HTTPException(status_code=404, detail="章节不存在")
    await _get_owned_work(db, ch.work_id, user)

    cc = (await db.execute(select(ChapterContent).where(ChapterContent.chapter_id == ch.id))).scalar_one_or_none()
    if not cc:
        cc = ChapterContent(chapter_id=ch.id)
        db.add(cc)

    clean_html = sanitize_html(body.content_html)
    cc.draft_content_html = clean_html
    if body.title is not None:
        clean_title = sanitize_plain_text(body.title)[:200]
        if clean_title:
            cc.draft_title = clean_title
            if ch.status != WorkStatus.PUBLISHED.value:
                ch.title = clean_title

    if ch.status != WorkStatus.PUBLISHED.value:
        ch.word_count = count_words(clean_html)

    now = datetime.now(timezone.utc)
    cc.updated_at = now
    ch.updated_at = now
    await db.commit()
    return await get_studio_chapter(ch.id, user, db)


@router.post("/chapters/{chapter_id}/submit", response_model=SubmitResultOut)
async def submit_chapter(
    chapter_id: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ch = (await db.execute(select(Chapter).where(Chapter.id == chapter_id))).scalar_one_or_none()
    if not ch:
        raise HTTPException(status_code=404, detail="章节不存在")
    work = await _get_owned_work(db, ch.work_id, user)
    await _ensure_publish_requirements(db, work)

    cc = (await db.execute(select(ChapterContent).where(ChapterContent.chapter_id == ch.id))).scalar_one_or_none()
    draft_html = (cc.draft_content_html if cc else "").strip()
    if not draft_html or count_words(draft_html) == 0:
        raise HTTPException(status_code=400, detail="章节正文不能为空")

    now = datetime.now(timezone.utc)
    is_exempt = UserRole(user.role) in EXEMPT_REVIEW_ROLES
    flags = await get_feature_flags(db)
    review_body = bool(flags.get("review_published_body_edit", True))

    if is_exempt or (ch.status == WorkStatus.PUBLISHED.value and not review_body):
        if cc.draft_title:
            ch.title = cc.draft_title
        cc.content_html = draft_html
        cc.has_pending_revision = False
        ch.word_count = count_words(draft_html)
        ch.status = WorkStatus.PUBLISHED.value
        if not ch.published_at:
            ch.published_at = now
        ch.updated_at = now

        # Auto-publish parent collection for exempt authors if still in draft
        if work.status == WorkStatus.DRAFT.value and is_exempt:
            work.status = WorkStatus.PUBLISHED.value
            work.published_at = now
        await refresh_collection_stats(db, work)
        await db.commit()
        background_tasks.add_task(
            revalidate_nuxt_paths,
            ["/", "/collections", f"/collections/{work.id}", f"/collections/{work.id}/chapters/{ch.id}"],
        )
        return SubmitResultOut(
            id=ch.id,
            status=WorkStatus.PUBLISHED,
            published_directly=True,
            has_pending_revision=False,
            message="章节已免审直接发布上线" if is_exempt else "章节修改已免审即时更新上线",
        )
    else:
        if ch.status == WorkStatus.PUBLISHED.value:
            cc.has_pending_revision = True
            ch.updated_at = now
            await db.commit()
            background_tasks.add_task(
                notify_reviewers_background,
                title=f"{work.title} · {cc.draft_title or ch.title}",
                kind_label="章节",
                author_nickname=user.nickname,
                is_revision=True,
            )
            return SubmitResultOut(
                id=ch.id,
                status=WorkStatus.PUBLISHED,
                published_directly=False,
                has_pending_revision=True,
                message="章节修订版已提交编辑审核，审核期间线上保持原内容",
            )
        else:
            if cc.draft_title:
                ch.title = cc.draft_title
            ch.word_count = count_words(draft_html)
            ch.status = WorkStatus.PENDING_REVIEW.value
            ch.updated_at = now
            # If parent collection is still draft, also submit parent collection so editor sees it
            if work.status == WorkStatus.DRAFT.value:
                work.status = WorkStatus.PENDING_REVIEW.value
                work.updated_at = now
            await db.commit()
            background_tasks.add_task(
                notify_reviewers_background,
                title=f"{work.title} · {ch.title}",
                kind_label="章节",
                author_nickname=user.nickname,
                is_revision=False,
            )
            return SubmitResultOut(
                id=ch.id,
                status=WorkStatus.PENDING_REVIEW,
                published_directly=False,
                has_pending_revision=False,
                message="章节已提交审核，请等待编辑审阅",
            )


@router.patch("/works/{work_id}/chapters/reorder")
async def reorder_chapters(
    work_id: int,
    body: ChapterReorderRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = await _get_owned_work(db, work_id, user)
    rows = (await db.execute(select(Chapter).where(Chapter.work_id == work.id))).scalars().all()
    by_id = {c.id: c for c in rows}
    order = 1
    for cid in body.chapter_ids:
        if cid in by_id:
            by_id[cid].sort_order = order
            order += 1
    await db.commit()
    return {"message": "章节顺序已更新"}


@router.delete("/chapters/{chapter_id}")
async def delete_chapter(
    chapter_id: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ch = (await db.execute(select(Chapter).where(Chapter.id == chapter_id))).scalar_one_or_none()
    if not ch:
        raise HTTPException(status_code=404, detail="章节不存在")
    work = await _get_owned_work(db, ch.work_id, user)
    was_pub = ch.status == WorkStatus.PUBLISHED.value
    await db.delete(ch)
    await db.flush()
    await refresh_collection_stats(db, work)
    await db.commit()
    if was_pub:
        background_tasks.add_task(revalidate_nuxt_paths, ["/", f"/collections/{work.id}"])
    return {"message": "章节已删除"}


# ---------- Tags, Covers & My Reviews ----------

@router.get("/tags", response_model=list[TagOut])
async def search_tags(q: str | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Tag)
    if q and q.strip():
        stmt = stmt.where(Tag.name.ilike(f"%{q.strip()}%"))
    rows = (await db.execute(stmt.order_by(desc(Tag.usage_count), Tag.id.asc()).limit(50))).scalars().all()
    return [TagOut.model_validate(t) for t in rows]


@router.post("/tags", response_model=TagOut, status_code=status.HTTP_201_CREATED)
async def create_custom_tag(
    body: TagCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    flags = await get_feature_flags(db)
    if not flags.get("allow_custom_tags", True) and UserRole(user.role) not in EDITOR_ROLES:
        raise HTTPException(status_code=403, detail="当前未开放自定义标签功能")

    clean = sanitize_plain_text(body.name)[:40]
    if not clean:
        raise HTTPException(status_code=400, detail="标签名不能为空")

    existing = (await db.execute(select(Tag).where(Tag.name == clean))).scalar_one_or_none()
    if existing:
        return TagOut.model_validate(existing)

    base_slug = make_slug(clean, prefix="tag")
    slug = base_slug
    idx = 1
    while (await db.execute(select(Tag.id).where(Tag.slug == slug))).scalar_one_or_none():
        idx += 1
        slug = f"{base_slug}-{idx}"

    tag = Tag(
        name=clean,
        slug=slug,
        is_featured=body.is_featured if UserRole(user.role) in EDITOR_ROLES else False,
        created_by=user.id,
        usage_count=0,
    )
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return TagOut.model_validate(tag)


@router.post("/uploads/cover")
async def upload_cover(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_rate_limit(f"upload_cover:{user.id}", limit=25, window_seconds=300, detail="上传封面过于频繁")
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持上传图片文件")

    raw = await file.read()
    max_bytes = settings.MAX_COVER_SIZE_MB * 1024 * 1024
    if len(raw) > max_bytes:
        raise HTTPException(status_code=400, detail=f"图片不能超过 {settings.MAX_COVER_SIZE_MB}MB")

    try:
        img = Image.open(BytesIO(raw))
        img = img.convert("RGB")
        # Resize smoothly to max width 960px, preserving aspect ratio & stripping EXIF
        max_w = 960
        if img.width > max_w:
            ratio = max_w / float(img.width)
            img = img.resize((max_w, int(img.height * ratio)), Image.Resampling.LANCZOS)

        buf = BytesIO()
        img.save(buf, format="WEBP", quality=84, method=4)
        webp_bytes = buf.getvalue()
    except Exception:
        raise HTTPException(status_code=400, detail="无法解析该图片文件，请换一张尝试")

    rel_dir, filename = generate_dated_upload_target("covers", "webp")
    return await save_image_dual(db, subdir=rel_dir, filename=filename, data=webp_bytes, content_type="image/webp")


@router.get("/reviews", response_model=list[ReviewRecordOut])
async def list_my_review_records(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(ReviewRecord)
            .where(ReviewRecord.author_id == user.id)
            .order_by(desc(ReviewRecord.created_at))
            .limit(40)
        )
    ).scalars().all()
    return [
        ReviewRecordOut(
            id=r.id,
            target_type=r.target_type,
            target_id=r.target_id,
            target_title=r.target_title,
            action=r.action,
            reason=r.reason,
            reviewer=UserBrief.model_validate(r.reviewer) if r.reviewer else None,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/featured-application")
async def get_my_featured_application_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    apps = (
        await db.execute(
            select(FeaturedAuthorApplication)
            .where(FeaturedAuthorApplication.user_id == user.id)
            .order_by(desc(FeaturedAuthorApplication.created_at))
            .limit(20)
        )
    ).scalars().all()

    pub_works = (
        await db.execute(
            select(Work)
            .where(Work.author_id == user.id, Work.status == WorkStatus.PUBLISHED.value)
            .order_by(desc(func.coalesce(Work.last_chapter_at, Work.published_at)))
            .limit(30)
        )
    ).scalars().all()
    work_map = {w.id: {"id": w.id, "title": w.title, "work_type": w.work_type, "word_count": w.word_count} for w in pub_works}

    has_pending = any(a.status == FeaturedApplicationStatus.PENDING.value for a in apps)
    is_author = UserRole(user.role) == UserRole.AUTHOR

    return {
        "role": user.role,
        "can_apply": is_author and not has_pending,
        "has_pending": has_pending,
        "published_works": list(work_map.values()),
        "applications": [
            {
                "id": a.id,
                "reason": a.reason,
                "sample_works": [work_map[wid] for wid in (a.sample_work_ids or []) if wid in work_map],
                "status": a.status,
                "review_note": a.review_note,
                "reviewer": UserBrief.model_validate(a.reviewer) if a.reviewer else None,
                "created_at": a.created_at,
                "reviewed_at": a.reviewed_at,
            }
            for a in apps
        ],
    }


@router.post("/featured-application", status_code=status.HTTP_201_CREATED)
async def submit_featured_application(
    body: FeaturedApplicationCreateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_rate_limit(f"featured_apply:{user.id}", limit=5, window_seconds=86400, detail="申请提交过于频繁，请明日再试")

    if UserRole(user.role) != UserRole.AUTHOR:
        raise HTTPException(status_code=400, detail="你当前身份已具备免审核直出权益，无需重复申请特约作者")

    existing_pending = (
        await db.execute(
            select(FeaturedAuthorApplication.id)
            .where(
                FeaturedAuthorApplication.user_id == user.id,
                FeaturedAuthorApplication.status == FeaturedApplicationStatus.PENDING.value,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing_pending:
        raise HTTPException(status_code=409, detail="你已有一条正在审批中的申请，请耐心等待超级管理员处理")

    clean_reason = sanitize_plain_text(body.reason)[:1500]
    if len(clean_reason) < 10:
        raise HTTPException(status_code=400, detail="申请说明至少填写 10 个字，方便站长了解你的创作经历")

    # Verify sample works belong to current user
    valid_sample_ids: list[int] = []
    if body.sample_work_ids:
        owned_ids = set(
            (
                await db.execute(
                    select(Work.id).where(
                        Work.author_id == user.id,
                        Work.status == WorkStatus.PUBLISHED.value,
                        Work.id.in_(body.sample_work_ids[:5]),
                    )
                )
            ).scalars().all()
        )
        valid_sample_ids = [wid for wid in body.sample_work_ids[:5] if wid in owned_ids]

    pub_count = int(
        (
            await db.execute(
                select(func.count(Work.id)).where(
                    Work.author_id == user.id, Work.status == WorkStatus.PUBLISHED.value
                )
            )
        ).scalar_one()
    )

    app_row = FeaturedAuthorApplication(
        user_id=user.id,
        reason=clean_reason,
        sample_work_ids=valid_sample_ids,
        status=FeaturedApplicationStatus.PENDING.value,
    )
    db.add(app_row)
    await db.commit()
    await db.refresh(app_row)

    background_tasks.add_task(
        notify_featured_application_background,
        applicant_nickname=user.nickname,
        applicant_email=user.email,
        published_works=pub_count,
        reason=clean_reason,
    )
    return {"id": app_row.id, "status": app_row.status, "message": "特约作者申请已提交，请等待超级管理员审批"}
