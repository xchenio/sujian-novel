from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.rate_limit import get_client_ip
from app.core.sanitizer import sanitize_plain_text
from app.db.session import get_db
from app.models import Bookmark, Chapter, Comment, User, Work
from app.models.enums import CommentStatus, EDITOR_ROLES, UserRole, WorkStatus
from app.schemas.auth import UserBrief
from app.schemas.community import BookmarkOut, BookmarkUpdateRequest, CommentCreateRequest, CommentOut
from app.services.anti_abuse import enforce_comment_anti_spam, get_security_config
from app.services.work_helpers import build_work_cards, get_feature_flags

router = APIRouter(tags=["Community"])


@router.post("/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
async def create_comment(
    body: CommentCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ip = get_client_ip(request)
    flags = await get_feature_flags(db)
    if not flags.get("allow_comments", True):
        raise HTTPException(status_code=403, detail="站点当前已关闭评论功能")

    work = (
        await db.execute(
            select(Work).where(Work.id == body.work_id, Work.status == WorkStatus.PUBLISHED.value)
        )
    ).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在或未发布")

    if body.chapter_id is not None:
        ch = (
            await db.execute(
                select(Chapter).where(
                    Chapter.id == body.chapter_id,
                    Chapter.work_id == work.id,
                    Chapter.status == WorkStatus.PUBLISHED.value,
                )
            )
        ).scalar_one_or_none()
        if not ch:
            raise HTTPException(status_code=404, detail="章节不存在或未发布")

    parent_id = body.parent_id
    reply_to_user_id: int | None = None
    reply_to_user_obj: User | None = None
    if parent_id is not None:
        parent = (
            await db.execute(
                select(Comment).where(
                    Comment.id == parent_id,
                    Comment.work_id == work.id,
                    Comment.status == CommentStatus.VISIBLE.value,
                )
            )
        ).scalar_one_or_none()
        if not parent:
            raise HTTPException(status_code=404, detail="回复的评论不存在")
        # Flatten nesting to 2 levels max, while preserving @reply_to_user when replying to a reply
        if parent.parent_id is not None:
            reply_to_user_id = parent.user_id
            reply_to_user_obj = parent.user
            parent_id = parent.parent_id

    clean_content = sanitize_plain_text(body.content)
    if not clean_content:
        raise HTTPException(status_code=400, detail="评论内容不能为空")

    sec_cfg = await get_security_config(db)
    result_status = await enforce_comment_anti_spam(
        db,
        sec_cfg,
        user=user,
        ip=ip,
        clean_content=clean_content,
        captcha_token=body.captcha_token,
        captcha_answer=body.captcha_answer,
        website=body.website,
    )

    comment = Comment(
        work_id=work.id,
        chapter_id=body.chapter_id,
        user_id=user.id,
        parent_id=parent_id,
        reply_to_user_id=reply_to_user_id,
        content=clean_content[:1500],
        status=result_status,
    )
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    return CommentOut(
        id=comment.id,
        work_id=comment.work_id,
        chapter_id=comment.chapter_id,
        parent_id=comment.parent_id,
        content=comment.content,
        status=comment.status,
        created_at=comment.created_at,
        user=UserBrief.model_validate(user),
        reply_to_user=UserBrief.model_validate(reply_to_user_obj) if reply_to_user_obj else None,
        replies=[],
    )


@router.delete("/comments/{comment_id}")
async def delete_comment(
    comment_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    comment = (await db.execute(select(Comment).where(Comment.id == comment_id))).scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")

    work = (await db.execute(select(Work).where(Work.id == comment.work_id))).scalar_one_or_none()
    is_editor = UserRole(user.role) in EDITOR_ROLES
    is_work_author = bool(work and work.author_id == user.id)
    if comment.user_id != user.id and not is_work_author and not is_editor:
        raise HTTPException(status_code=403, detail="无权删除他人评论")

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

    await db.commit()
    return {"message": "评论已删除", "deleted_replies": deleted_replies}


@router.get("/bookmarks", response_model=list[BookmarkOut])
async def list_my_bookmarks(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Bookmark)
            .where(Bookmark.user_id == user.id)
            .order_by(desc(Bookmark.updated_at))
        )
    ).scalars().all()

    valid_rows = [b for b in rows if b.work and b.work.status == WorkStatus.PUBLISHED.value]
    cards = await build_work_cards(db, [b.work for b in valid_rows])
    card_map = {c.id: c for c in cards}

    return [
        BookmarkOut(
            work_id=b.work_id,
            last_chapter_id=b.last_chapter_id,
            scroll_ratio=b.scroll_ratio,
            updated_at=b.updated_at,
            work=card_map[b.work_id],
        )
        for b in valid_rows
        if b.work_id in card_map
    ]


@router.put("/bookmarks/{work_id}")
async def upsert_bookmark(
    work_id: int,
    body: BookmarkUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work = (
        await db.execute(
            select(Work).where(Work.id == work_id, Work.status == WorkStatus.PUBLISHED.value)
        )
    ).scalar_one_or_none()
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")

    bm = (
        await db.execute(
            select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.work_id == work_id)
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if bm:
        if body.last_chapter_id is not None:
            bm.last_chapter_id = body.last_chapter_id
        bm.scroll_ratio = body.scroll_ratio
        bm.updated_at = now
    else:
        db.add(
            Bookmark(
                user_id=user.id,
                work_id=work_id,
                last_chapter_id=body.last_chapter_id,
                scroll_ratio=body.scroll_ratio,
                updated_at=now,
            )
        )
    await db.commit()
    return {"bookmarked": True}


@router.delete("/bookmarks/{work_id}")
async def delete_bookmark(
    work_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    bm = (
        await db.execute(
            select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.work_id == work_id)
        )
    ).scalar_one_or_none()
    if bm:
        await db.delete(bm)
        await db.commit()
    return {"bookmarked": False}
