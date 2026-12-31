from datetime import datetime, timezone
from html import escape as html_escape
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache_hook import revalidate_nuxt_paths
from app.core.deps import require_roles
from app.core.sanitizer import count_words, sanitize_plain_text
from app.db.session import get_db
from app.models import Chapter, ChapterContent, Comment, ReviewRecord, User, Work, WorkContent
from app.models.enums import CommentStatus, ReviewAction, UserRole, WorkStatus, WorkType
from app.schemas.auth import UserBrief
from app.schemas.community import (
    FeatureWorkRequest,
    ReviewActionRequest,
    ReviewDetailOut,
    ReviewQueueItemOut,
)
from app.schemas.work import CategoryOut, TagOut
from app.services.audit import record_audit
from app.services.email import notify_author_approved_background
from app.services.work_helpers import get_feature_flags, refresh_collection_stats, sync_work_tags

router = APIRouter(prefix="/editor", tags=["Editor"])
editor_dep = require_roles(UserRole.EDITOR, UserRole.SUPER_ADMIN)


@router.get("/queue/count")
async def get_review_queue_count(
    _editor: User = Depends(editor_dep),
    db: AsyncSession = Depends(get_db),
):
    pending_works = (
        await db.execute(select(func.count(Work.id)).where(Work.status == WorkStatus.PENDING_REVIEW.value))
    ).scalar_one()
    pending_revs = (
        await db.execute(
            select(func.count(WorkContent.work_id))
            .join(Work, Work.id == WorkContent.work_id)
            .where(
                Work.status == WorkStatus.PUBLISHED.value,
                WorkContent.has_pending_revision.is_(True),
            )
        )
    ).scalar_one()
    pending_chapters = (
        await db.execute(
            select(func.count(Chapter.id)).where(Chapter.status == WorkStatus.PENDING_REVIEW.value)
        )
    ).scalar_one()
    pending_ch_revs = (
        await db.execute(
            select(func.count(ChapterContent.chapter_id))
            .join(Chapter, Chapter.id == ChapterContent.chapter_id)
            .where(
                Chapter.status == WorkStatus.PUBLISHED.value,
                ChapterContent.has_pending_revision.is_(True),
            )
        )
    ).scalar_one()
    return {
        "pending_count": int((pending_works or 0) + (pending_revs or 0) + (pending_chapters or 0) + (pending_ch_revs or 0))
    }


@router.get("/queue", response_model=list[ReviewQueueItemOut])
async def list_review_queue(
    _editor: User = Depends(editor_dep),
    db: AsyncSession = Depends(get_db),
):
    items: list[ReviewQueueItemOut] = []

    # 1. Pending new works (singles & collections)
    pending_works = (
        await db.execute(
            select(Work)
            .where(Work.status == WorkStatus.PENDING_REVIEW.value)
            .order_by(desc(Work.updated_at))
        )
    ).scalars().all()
    for w in pending_works:
        items.append(
            ReviewQueueItemOut(
                target_type="work",
                target_id=w.id,
                work_id=w.id,
                work_type=w.work_type,
                title=w.title,
                summary=w.summary,
                cover_url=w.cover_url,
                word_count=w.word_count,
                is_revision=False,
                author=UserBrief.model_validate(w.author),
                submitted_at=w.updated_at,
            )
        )

    # 2. Published works (singles & collections) with pending revision
    rev_works = (
        await db.execute(
            select(Work, WorkContent)
            .join(WorkContent, WorkContent.work_id == Work.id)
            .where(
                Work.status == WorkStatus.PUBLISHED.value,
                WorkContent.has_pending_revision.is_(True),
            )
            .order_by(desc(WorkContent.updated_at))
        )
    ).all()
    for w, wc in rev_works:
        items.append(
            ReviewQueueItemOut(
                target_type="work",
                target_id=w.id,
                work_id=w.id,
                work_type=w.work_type,
                title=wc.draft_title or w.title,
                summary=wc.draft_summary if wc.draft_summary is not None else w.summary,
                cover_url=wc.draft_cover_url or w.cover_url,
                word_count=count_words(wc.draft_content_html) if w.work_type == WorkType.SINGLE.value else w.word_count,
                is_revision=True,
                author=UserBrief.model_validate(w.author),
                submitted_at=wc.updated_at,
            )
        )

    # 3. Pending new chapters & chapter revisions
    pending_chapters = (
        await db.execute(
            select(Chapter, Work, ChapterContent)
            .join(Work, Work.id == Chapter.work_id)
            .join(ChapterContent, ChapterContent.chapter_id == Chapter.id)
            .where(
                (Chapter.status == WorkStatus.PENDING_REVIEW.value)
                | (
                    (Chapter.status == WorkStatus.PUBLISHED.value)
                    & (ChapterContent.has_pending_revision.is_(True))
                )
            )
            .order_by(desc(Chapter.updated_at))
        )
    ).all()
    for ch, w, cc in pending_chapters:
        is_rev = ch.status == WorkStatus.PUBLISHED.value and cc.has_pending_revision
        items.append(
            ReviewQueueItemOut(
                target_type="chapter",
                target_id=ch.id,
                work_id=w.id,
                work_type=w.work_type,
                title=(cc.draft_title or ch.title) if is_rev else ch.title,
                parent_work_title=w.title,
                summary=w.summary,
                cover_url=w.cover_url,
                word_count=count_words(cc.draft_content_html),
                is_revision=is_rev,
                author=UserBrief.model_validate(w.author),
                submitted_at=cc.updated_at if is_rev else ch.updated_at,
            )
        )

    items.sort(key=lambda x: x.submitted_at, reverse=True)
    return items


@router.get("/queue/{target_type}/{target_id}", response_model=ReviewDetailOut)
async def get_review_detail(
    target_type: str,
    target_id: int,
    _editor: User = Depends(editor_dep),
    db: AsyncSession = Depends(get_db),
):
    if target_type == "work":
        work = (await db.execute(select(Work).where(Work.id == target_id))).scalar_one_or_none()
        if not work:
            raise HTTPException(status_code=404, detail="稿件不存在")
        wc = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()
        is_rev = bool(wc and wc.has_pending_revision and work.status == WorkStatus.PUBLISHED.value)
        if work.work_type == WorkType.SINGLE.value:
            draft_html = wc.draft_content_html if wc else ""
            pub_html = wc.content_html if (wc and is_rev) else None
        else:
            draft_html = (
                "<p>（本次为作品集名称、简介、封面或标签修改审核，请重点查验上方封面、标题、简介与标签）</p>"
                if is_rev
                else "<p>（新作品集基础信息审核，请查验上方封面、标题、简介与标签）</p>"
            )
            pub_html = (
                f"<p><strong>原名称：</strong>{html_escape(work.title)}</p>"
                f"<p><strong>原简介：</strong>{html_escape(work.summary or '（无）')}</p>"
                if is_rev
                else None
            )

        preview_tags = [TagOut.model_validate(t) for t in (work.tags or [])]
        if is_rev and wc and isinstance(wc.draft_tag_names, list):
            preview_tags = [
                TagOut(id=-(i + 1), name=str(name), slug=f"draft-{i}", is_featured=False, usage_count=0)
                for i, name in enumerate(wc.draft_tag_names)
            ]

        return ReviewDetailOut(
            target_type="work",
            target_id=work.id,
            work_id=work.id,
            work_type=work.work_type,
            title=(wc.draft_title or work.title) if (wc and is_rev) else work.title,
            summary=(wc.draft_summary if (wc and is_rev and wc.draft_summary is not None) else work.summary),
            cover_url=(wc.draft_cover_url or work.cover_url) if (wc and is_rev) else work.cover_url,
            word_count=count_words(draft_html) if work.work_type == WorkType.SINGLE.value else work.word_count,
            is_revision=is_rev,
            author=UserBrief.model_validate(work.author),
            submitted_at=(wc.updated_at if (wc and is_rev) else work.updated_at),
            draft_content_html=draft_html,
            published_content_html=pub_html,
            category=CategoryOut.model_validate(work.category) if work.category else None,
            tags=preview_tags,
        )

    if target_type == "chapter":
        ch = (await db.execute(select(Chapter).where(Chapter.id == target_id))).scalar_one_or_none()
        if not ch:
            raise HTTPException(status_code=404, detail="章节不存在")
        work = (await db.execute(select(Work).where(Work.id == ch.work_id))).scalar_one()
        cc = (await db.execute(select(ChapterContent).where(ChapterContent.chapter_id == ch.id))).scalar_one_or_none()
        is_rev = bool(cc and cc.has_pending_revision and ch.status == WorkStatus.PUBLISHED.value)
        draft_html = cc.draft_content_html if cc else ""
        return ReviewDetailOut(
            target_type="chapter",
            target_id=ch.id,
            work_id=work.id,
            work_type=work.work_type,
            title=(cc.draft_title or ch.title) if (cc and is_rev) else ch.title,
            parent_work_title=work.title,
            summary=work.summary,
            cover_url=work.cover_url,
            word_count=count_words(draft_html),
            is_revision=is_rev,
            author=UserBrief.model_validate(work.author),
            submitted_at=(cc.updated_at if (cc and is_rev) else ch.updated_at),
            draft_content_html=draft_html,
            published_content_html=cc.content_html if (cc and is_rev) else None,
            category=CategoryOut.model_validate(work.category) if work.category else None,
            tags=[TagOut.model_validate(t) for t in (work.tags or [])],
        )

    raise HTTPException(status_code=400, detail="未知的审核目标类型")


@router.post("/review")
async def process_review(
    body: ReviewActionRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    editor: User = Depends(editor_dep),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    clean_reason = sanitize_plain_text(body.reason or "")[:1000] or None
    if body.action in (ReviewAction.REJECT, ReviewAction.UNPUBLISH) and not clean_reason:
        raise HTTPException(status_code=400, detail="退回或下架请填写具体原因，方便作者修改")

    ip = request.client.host if request.client else None

    if body.target_type == "work":
        work = (await db.execute(select(Work).where(Work.id == body.target_id))).scalar_one_or_none()
        if not work:
            raise HTTPException(status_code=404, detail="作品不存在")
        wc = (await db.execute(select(WorkContent).where(WorkContent.work_id == work.id))).scalar_one_or_none()

        if body.action == ReviewAction.APPROVE:
            if wc:
                if wc.draft_title:
                    work.title = wc.draft_title
                if wc.draft_summary is not None:
                    work.summary = wc.draft_summary or None
                if wc.draft_cover_url:
                    work.cover_url = wc.draft_cover_url
                if isinstance(wc.draft_tag_names, list):
                    flags = await get_feature_flags(db)
                    allow_custom_tags = bool(flags.get("allow_custom_tags", True))
                    await sync_work_tags(
                        db,
                        work,
                        tag_ids=None,
                        tag_names=[str(t) for t in wc.draft_tag_names],
                        creator_id=work.author_id,
                        allow_create=allow_custom_tags,
                    )
                if work.work_type == WorkType.SINGLE.value:
                    wc.content_html = wc.draft_content_html
                    work.word_count = count_words(wc.content_html)
                wc.has_pending_revision = False
                wc.draft_cover_url = None
                wc.draft_tag_names = None
            work.status = WorkStatus.PUBLISHED.value
            if not work.published_at:
                work.published_at = now
            work.updated_at = now
        elif body.action == ReviewAction.REJECT:
            if wc and wc.has_pending_revision and work.status == WorkStatus.PUBLISHED.value:
                wc.has_pending_revision = False
            else:
                work.status = WorkStatus.REJECTED.value
            work.updated_at = now
        elif body.action == ReviewAction.UNPUBLISH:
            work.status = WorkStatus.UNPUBLISHED.value
            work.is_featured = False
            work.updated_at = now

        db.add(
            ReviewRecord(
                target_type="work",
                target_id=work.id,
                target_title=work.title,
                author_id=work.author_id,
                reviewer_id=editor.id,
                action=body.action.value,
                reason=clean_reason,
            )
        )
        await record_audit(
            db,
            actor_id=editor.id,
            action=f"review_work_{body.action.value}",
            target_type="work",
            target_id=work.id,
            detail={"title": work.title, "reason": clean_reason},
            ip_address=ip,
        )
        await db.commit()
        if body.action == ReviewAction.APPROVE and work.author and work.author.email:
            background_tasks.add_task(
                notify_author_approved_background,
                author_email=work.author.email,
                author_nickname=work.author.nickname,
                title=work.title,
                kind_label="单篇" if work.work_type == WorkType.SINGLE.value else "作品集",
                note=clean_reason,
            )
        background_tasks.add_task(
            revalidate_nuxt_paths,
            ["/", "/singles", "/collections", f"/singles/{work.id}", f"/collections/{work.id}"],
        )
        return {"message": "审稿处理完成"}

    if body.target_type == "chapter":
        ch = (await db.execute(select(Chapter).where(Chapter.id == body.target_id))).scalar_one_or_none()
        if not ch:
            raise HTTPException(status_code=404, detail="章节不存在")
        work = (await db.execute(select(Work).where(Work.id == ch.work_id))).scalar_one()
        cc = (await db.execute(select(ChapterContent).where(ChapterContent.chapter_id == ch.id))).scalar_one_or_none()

        if body.action == ReviewAction.APPROVE:
            if cc:
                if cc.draft_title:
                    ch.title = cc.draft_title
                cc.content_html = cc.draft_content_html
                cc.has_pending_revision = False
                ch.word_count = count_words(cc.content_html)
            ch.status = WorkStatus.PUBLISHED.value
            if not ch.published_at:
                ch.published_at = now
            ch.updated_at = now
            # Also publish parent collection if it was waiting for approval
            if work.status in (WorkStatus.PENDING_REVIEW.value, WorkStatus.DRAFT.value):
                work.status = WorkStatus.PUBLISHED.value
                if not work.published_at:
                    work.published_at = now
            await refresh_collection_stats(db, work)
        elif body.action == ReviewAction.REJECT:
            if cc and cc.has_pending_revision and ch.status == WorkStatus.PUBLISHED.value:
                cc.has_pending_revision = False
            else:
                ch.status = WorkStatus.REJECTED.value
            ch.updated_at = now
        elif body.action == ReviewAction.UNPUBLISH:
            ch.status = WorkStatus.UNPUBLISHED.value
            ch.updated_at = now
            await refresh_collection_stats(db, work)

        db.add(
            ReviewRecord(
                target_type="chapter",
                target_id=ch.id,
                target_title=f"{work.title} · {ch.title}",
                author_id=work.author_id,
                reviewer_id=editor.id,
                action=body.action.value,
                reason=clean_reason,
            )
        )
        await record_audit(
            db,
            actor_id=editor.id,
            action=f"review_chapter_{body.action.value}",
            target_type="chapter",
            target_id=ch.id,
            detail={"work_id": work.id, "chapter_title": ch.title, "reason": clean_reason},
            ip_address=ip,
        )
        await db.commit()
        if body.action == ReviewAction.APPROVE and work.author and work.author.email:
            background_tasks.add_task(
                notify_author_approved_background,
                author_email=work.author.email,
                author_nickname=work.author.nickname,
                title=f"{work.title} · {ch.title}",
                kind_label="章节",
                note=clean_reason,
            )
        background_tasks.add_task(
            revalidate_nuxt_paths,
            ["/", "/collections", f"/collections/{work.id}", f"/collections/{work.id}/chapters/{ch.id}"],
        )
        return {"message": "章节审稿处理完成"}

    raise HTTPException(status_code=400, detail="不支持的目标类型")


@router.patch("/works/{work_id}/feature")
async def toggle_feature_work(
    work_id: int,
    body: FeatureWorkRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    editor: User = Depends(editor_dep),
    db: AsyncSession = Depends(get_db),
):
    work = (await db.execute(select(Work).where(Work.id == work_id))).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")
    work.is_featured = body.is_featured
    work.featured_order = body.featured_order
    await record_audit(
        db,
        actor_id=editor.id,
        action="feature_work",
        target_type="work",
        target_id=work.id,
        detail={"is_featured": body.is_featured, "featured_order": body.featured_order},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    background_tasks.add_task(revalidate_nuxt_paths, ["/"])
    return {"is_featured": work.is_featured, "featured_order": work.featured_order}


@router.delete("/comments/{comment_id}")
async def editor_delete_comment(
    comment_id: int,
    request: Request,
    editor: User = Depends(editor_dep),
    db: AsyncSession = Depends(get_db),
):
    comment = (await db.execute(select(Comment).where(Comment.id == comment_id))).scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")
    comment.status = CommentStatus.DELETED.value
    deleted_replies = 0
    if comment.parent_id is None:
        res = await db.execute(
            update(Comment)
            .where(
                Comment.parent_id == comment.id,
                Comment.status == CommentStatus.VISIBLE.value,
            )
            .values(status=CommentStatus.DELETED.value)
        )
        deleted_replies = int(res.rowcount or 0)
    await record_audit(
        db,
        actor_id=editor.id,
        action="delete_comment",
        target_type="comment",
        target_id=comment.id,
        detail={"work_id": comment.work_id, "deleted_replies": deleted_replies},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"message": "评论已删除", "deleted_replies": deleted_replies}
