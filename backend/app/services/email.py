from email.message import EmailMessage
import logging
import re
import aiosmtplib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models import SiteSetting, User
from app.models.enums import UserRole

logger = logging.getLogger("sujian.email")
_EMAIL_SPLIT_RE = re.compile(r"[,;\s]+")


async def _get_smtp_config(db: AsyncSession) -> dict:
    res = await db.execute(select(SiteSetting).where(SiteSetting.key == "smtp"))
    setting = res.scalar_one_or_none()
    db_cfg = setting.value if setting and isinstance(setting.value, dict) else {}
    return {
        "host": db_cfg.get("host") or settings.SMTP_HOST,
        "port": int(db_cfg.get("port") or settings.SMTP_PORT or 465),
        "use_tls": bool(db_cfg.get("use_tls", settings.SMTP_USE_TLS)),
        "user": db_cfg.get("user") or settings.SMTP_USER,
        "password": db_cfg.get("password") or settings.SMTP_PASSWORD,
        "from_email": db_cfg.get("from_email") or settings.SMTP_FROM or settings.SMTP_USER,
    }


async def send_plain_email(
    db: AsyncSession,
    to_email: str,
    subject: str,
    body: str,
) -> bool:
    """Send a plain text email via configured SMTP. Returns True if sent over SMTP, False if dev-logged."""
    smtp = await _get_smtp_config(db)
    if not smtp["host"] or not smtp["user"] or not smtp["password"]:
        logger.warning(
            "=== [DEV EMAIL] To: %s | Subject: %s ===\n%s",
            to_email,
            subject,
            body,
        )
        return False

    msg = EmailMessage()
    msg["From"] = smtp["from_email"] or smtp["user"]
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    await aiosmtplib.send(
        msg,
        hostname=smtp["host"],
        port=smtp["port"],
        username=smtp["user"],
        password=smtp["password"],
        use_tls=smtp["use_tls"],
        timeout=15,
    )
    return True


async def send_verification_email(
    db: AsyncSession,
    to_email: str,
    code: str,
    purpose: str,
) -> bool:
    subject_map = {
        "register": f"【{settings.APP_NAME}】注册邮箱验证码",
        "reset_password": f"【{settings.APP_NAME}】重置密码验证码",
        "change_email": f"【{settings.APP_NAME}】换绑邮箱验证码",
    }
    subject = subject_map.get(purpose, f"【{settings.APP_NAME}】邮箱验证码")
    body = (
        f"你好：\n\n"
        f"你的验证码为：{code}\n"
        f"该验证码在 10 分钟内有效，请勿泄露给他人。\n\n"
        f"如非本人操作，请忽略此邮件。\n"
        f"—— {settings.APP_NAME}"
    )
    return await send_plain_email(db, to_email, subject, body)


async def get_review_notification_config(db: AsyncSession) -> dict:
    res = await db.execute(select(SiteSetting).where(SiteSetting.key == "review_notifications"))
    setting = res.scalar_one_or_none()
    defaults = {
        "enabled": False,
        "notify_super_admin": True,
        "super_admin_email": "",
        "notify_all_editors": False,
        "notify_selected_users": False,
        "selected_user_ids": [],
        "notify_author_on_approve": True,
        "notify_super_admin_on_featured_apply": True,
        "notify_applicant_on_featured_review": True,
    }
    if setting and isinstance(setting.value, dict):
        defaults.update(setting.value)
    return defaults


async def resolve_review_recipients(db: AsyncSession, cfg: dict) -> list[str]:
    recipients: set[str] = set()

    if cfg.get("notify_super_admin"):
        raw = str(cfg.get("super_admin_email") or "").strip()
        for piece in _EMAIL_SPLIT_RE.split(raw):
            addr = piece.strip().lower()
            if "@" in addr and "." in addr.split("@")[-1]:
                recipients.add(addr)

    if cfg.get("notify_all_editors"):
        editor_emails = (
            await db.execute(
                select(User.email).where(User.role == UserRole.EDITOR.value, User.is_active.is_(True))
            )
        ).scalars().all()
        for addr in editor_emails:
            if addr:
                recipients.add(addr.lower())

    if cfg.get("notify_selected_users"):
        raw_ids = cfg.get("selected_user_ids") or []
        valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        if valid_ids:
            selected_emails = (
                await db.execute(
                    select(User.email).where(
                        User.id.in_(valid_ids),
                        User.role.in_([UserRole.EDITOR.value, UserRole.SUPER_ADMIN.value]),
                        User.is_active.is_(True),
                    )
                )
            ).scalars().all()
            for addr in selected_emails:
                if addr:
                    recipients.add(addr.lower())

    return sorted(recipients)


async def send_review_alert_emails(
    db: AsyncSession,
    *,
    title: str,
    kind_label: str,
    author_nickname: str,
    is_revision: bool = False,
    force_send: bool = False,
) -> dict:
    cfg = await get_review_notification_config(db)
    if not force_send and not cfg.get("enabled"):
        return {"sent": 0, "recipients": [], "smtp_used": False}

    recipients = await resolve_review_recipients(db, cfg)
    if not recipients:
        return {"sent": 0, "recipients": [], "smtp_used": False}

    site_row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "site_info"))).scalar_one_or_none()
    site_name = (
        site_row.value.get("site_name")
        if site_row and isinstance(site_row.value, dict) and site_row.value.get("site_name")
        else settings.APP_NAME
    )

    rev_tag = "（修订版）" if is_revision else ""
    subject = f"【{site_name}】有新的待审稿件：{title}{rev_tag}"
    body = (
        f"你好：\n\n"
        f"站点有新的待审核稿件，请登录后台「编务与审核 -> 待审稿件队列」及时处理。\n\n"
        f"· 稿件标题：{title}{rev_tag}\n"
        f"· 稿件类型：{kind_label}\n"
        f"· 投稿作者：{author_nickname}\n\n"
        f"—— {site_name}"
    )

    smtp_used = False
    sent = 0
    for addr in recipients:
        try:
            used = await send_plain_email(db, addr, subject, body)
            smtp_used = smtp_used or used
            sent += 1
        except Exception as exc:
            logger.error("Failed sending review alert email to %s: %s", addr, exc)

    return {"sent": sent, "recipients": recipients, "smtp_used": smtp_used}


async def notify_reviewers_background(
    *,
    title: str,
    kind_label: str,
    author_nickname: str,
    is_revision: bool = False,
) -> None:
    try:
        async with AsyncSessionLocal() as db:
            await send_review_alert_emails(
                db,
                title=title,
                kind_label=kind_label,
                author_nickname=author_nickname,
                is_revision=is_revision,
            )
    except Exception as exc:
        logger.error("Background review alert failed: %s", exc)


async def notify_author_approved_background(
    *,
    author_email: str,
    author_nickname: str,
    title: str,
    kind_label: str,
    note: str | None = None,
) -> None:
    """Send an approval notification email to the author when enabled in admin settings."""
    if not author_email:
        return
    try:
        async with AsyncSessionLocal() as db:
            cfg = await get_review_notification_config(db)
            if not cfg.get("notify_author_on_approve", False):
                return

            site_row = (
                await db.execute(select(SiteSetting).where(SiteSetting.key == "site_info"))
            ).scalar_one_or_none()
            site_name = (
                site_row.value.get("site_name")
                if site_row and isinstance(site_row.value, dict) and site_row.value.get("site_name")
                else settings.APP_NAME
            )

            subject = f"【{site_name}】你的稿件已审核通过：{title}"
            note_line = f"\n· 编辑寄语：{note}\n" if note else "\n"
            body = (
                f"{author_nickname} 你好：\n\n"
                f"好消息！你提交的稿件已通过编辑审核并正式发布上线：\n\n"
                f"· 稿件标题：{title}\n"
                f"· 稿件类型：{kind_label}"
                f"{note_line}\n"
                f"感谢你的创作与分享！\n"
                f"—— {site_name}"
            )
            await send_plain_email(db, author_email, subject, body)
    except Exception as exc:
        logger.error("Failed sending approval email to %s: %s", author_email, exc)


async def resolve_super_admin_emails(db: AsyncSession, cfg: dict) -> list[str]:
    recipients: set[str] = set()
    raw = str(cfg.get("super_admin_email") or "").strip()
    for piece in _EMAIL_SPLIT_RE.split(raw):
        addr = piece.strip().lower()
        if "@" in addr and "." in addr.split("@")[-1]:
            recipients.add(addr)
    if not recipients:
        admin_emails = (
            await db.execute(
                select(User.email).where(
                    User.role == UserRole.SUPER_ADMIN.value,
                    User.is_active.is_(True),
                )
            )
        ).scalars().all()
        for addr in admin_emails:
            if addr:
                recipients.add(addr.lower())
    return sorted(recipients)


async def notify_featured_application_background(
    *,
    applicant_nickname: str,
    applicant_email: str,
    published_works: int,
    reason: str,
) -> None:
    """Notify super admin(s) by email when an author applies for Featured Author status."""
    try:
        async with AsyncSessionLocal() as db:
            cfg = await get_review_notification_config(db)
            if not cfg.get("notify_super_admin_on_featured_apply", True):
                return
            recipients = await resolve_super_admin_emails(db, cfg)
            if not recipients:
                return

            site_row = (
                await db.execute(select(SiteSetting).where(SiteSetting.key == "site_info"))
            ).scalar_one_or_none()
            site_name = (
                site_row.value.get("site_name")
                if site_row and isinstance(site_row.value, dict) and site_row.value.get("site_name")
                else settings.APP_NAME
            )

            excerpt = reason.strip()[:300]
            subject = f"【{site_name}】有作者申请成为特约作者：{applicant_nickname}"
            body = (
                f"你好：\n\n"
                f"站点收到一条新的「特约作者」资格申请，请登录后台「超级管理员 → 用户与身份 → 特约作者申请」审批。\n\n"
                f"· 申请作者：{applicant_nickname}（{applicant_email}）\n"
                f"· 已发布作品数：{published_works} 部\n"
                f"· 申请说明：{excerpt}\n\n"
                f"—— {site_name}"
            )
            for addr in recipients:
                try:
                    await send_plain_email(db, addr, subject, body)
                except Exception as exc:
                    logger.error("Failed sending featured-apply email to %s: %s", addr, exc)
    except Exception as exc:
        logger.error("Background featured application alert failed: %s", exc)


async def notify_featured_application_result_background(
    *,
    applicant_email: str,
    applicant_nickname: str,
    approved: bool,
    note: str | None = None,
) -> None:
    """Notify applicant by email after super admin approves or rejects their Featured Author application."""
    if not applicant_email:
        return
    try:
        async with AsyncSessionLocal() as db:
            cfg = await get_review_notification_config(db)
            if not cfg.get("notify_applicant_on_featured_review", True):
                return

            site_row = (
                await db.execute(select(SiteSetting).where(SiteSetting.key == "site_info"))
            ).scalar_one_or_none()
            site_name = (
                site_row.value.get("site_name")
                if site_row and isinstance(site_row.value, dict) and site_row.value.get("site_name")
                else settings.APP_NAME
            )

            if approved:
                subject = f"【{site_name}】恭喜！你的特约作者申请已通过"
                note_line = f"\n· 站长寄语：{note}\n" if note else "\n"
                body = (
                    f"{applicant_nickname} 你好：\n\n"
                    f"恭喜你！超级管理员已批准你的「特约作者」申请。\n"
                    f"现在你发布新作品、连载章节及修订内容都将享受免审核直出权益。{note_line}\n"
                    f"期待你的更多精彩作品！\n"
                    f"—— {site_name}"
                )
            else:
                subject = f"【{site_name}】关于你的特约作者申请审批结果"
                note_line = f"\n· 审批反馈：{note}\n" if note else "\n"
                body = (
                    f"{applicant_nickname} 你好：\n\n"
                    f"感谢你提交「特约作者」申请，本次审批暂未通过。{note_line}\n"
                    f"你随时可以继续创作并在工作台重新提交申请。\n"
                    f"—— {site_name}"
                )
            await send_plain_email(db, applicant_email, subject, body)
    except Exception as exc:
        logger.error("Failed sending featured-result email to %s: %s", applicant_email, exc)
