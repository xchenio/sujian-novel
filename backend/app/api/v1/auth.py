from datetime import datetime, timedelta, timezone
from io import BytesIO
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from PIL import Image, ImageOps
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_current_user, get_current_user_optional
from app.core.rate_limit import enforce_rate_limit, get_client_ip, limiter
from app.core.sanitizer import sanitize_plain_text, sanitize_safe_url
from app.core.security import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    generate_otp_code,
    generate_refresh_token,
    hash_password,
    hash_token,
    needs_password_rehash,
    set_auth_cookies,
    verify_password,
)
from app.db.session import get_db
from app.models import EmailVerificationCode, RefreshToken, User
from app.models.enums import UserRole, VerificationPurpose
from app.schemas.auth import (
    AuthResponse,
    ChangeEmailConfirmRequest,
    ChangeEmailSendCodeRequest,
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SendCodeRequest,
    SendCodeResponse,
    UserMe,
    UserSessionOut,
)
from app.services.anti_abuse import (
    check_honeypot,
    check_ip_blocked,
    check_registration_email_policy,
    enforce_ip_daily_registration_limit,
    get_security_config,
    verify_human_challenge,
)
from app.services.email import send_verification_email
from app.services.storage import generate_dated_upload_target, save_image_dual
from app.services.work_helpers import get_feature_flags

router = APIRouter(prefix="/auth", tags=["Auth"])
_DUMMY_PASSWORD_HASH = hash_password("sujian-timing-defense-placeholder-only")


def _client_ip(request: Request) -> str:
    return get_client_ip(request)


async def _issue_session(
    db: AsyncSession,
    response: Response,
    request: Request,
    user: User,
) -> AuthResponse:
    access_token = create_access_token(user.id, user.role)
    raw_refresh = generate_refresh_token()
    now = datetime.now(timezone.utc)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            user_agent=(request.headers.get("User-Agent") or "")[:300],
            ip_address=_client_ip(request),
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    await db.commit()
    set_auth_cookies(response, access_token, raw_refresh)
    return AuthResponse(access_token=access_token, user=UserMe.model_validate(user))


@router.post("/send-code", response_model=SendCodeResponse)
async def send_email_code(
    body: SendCodeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    email = body.email.lower().strip()
    ip = _client_ip(request)
    now = datetime.now(timezone.utc)
    sec_cfg = await get_security_config(db)

    check_honeypot(body.website)
    check_ip_blocked(sec_cfg, ip)

    if body.purpose == VerificationPurpose.REGISTER:
        flags = await get_feature_flags(db)
        if not flags.get("allow_registration", True):
            raise HTTPException(status_code=403, detail="站点当前已暂停新用户注册")
        check_registration_email_policy(sec_cfg, email)
        enforce_ip_daily_registration_limit(sec_cfg, ip, consume=False)
        exists = (await db.execute(select(User.id).where(User.email == email))).scalar_one_or_none()
        if exists:
            raise HTTPException(status_code=409, detail="该邮箱已被注册，请直接登录")
    elif body.purpose == VerificationPurpose.RESET_PASSWORD:
        exists = (await db.execute(select(User.id).where(User.email == email))).scalar_one_or_none()
        if not exists:
            raise HTTPException(status_code=404, detail="未找到该邮箱对应的账号")

    # Verify human challenge (SVG math captcha or Cloudflare Turnstile) before sending email
    await verify_human_challenge(
        sec_cfg,
        scene="register",
        captcha_token=body.captcha_token,
        captcha_answer=body.captcha_answer,
        ip=ip,
    )

    # Rate limit: 1 per 60s per email, max 10 per hour per IP
    one_min_ago = now - timedelta(seconds=60)
    recent_email = (
        await db.execute(
            select(EmailVerificationCode.id)
            .where(
                EmailVerificationCode.email == email,
                EmailVerificationCode.purpose == body.purpose.value,
                EmailVerificationCode.created_at >= one_min_ago,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if recent_email:
        raise HTTPException(status_code=429, detail="发送过于频繁，请 60 秒后再试")

    one_hour_ago = now - timedelta(hours=1)
    ip_count = (
        await db.execute(
            select(func.count(EmailVerificationCode.id)).where(
                EmailVerificationCode.ip_address == ip,
                EmailVerificationCode.created_at >= one_hour_ago,
            )
        )
    ).scalar_one()
    if ip_count >= 15:
        raise HTTPException(status_code=429, detail="当前网络请求过于频繁，请稍后再试")

    code = generate_otp_code(6)
    db.add(
        EmailVerificationCode(
            email=email,
            purpose=body.purpose.value,
            code_hash=hash_token(f"{email}:{body.purpose.value}:{code}"),
            ip_address=ip,
            expires_at=now + timedelta(minutes=10),
        )
    )
    await db.commit()

    sent_real = await send_verification_email(db, email, code, body.purpose.value)
    return SendCodeResponse(
        message="验证码已发送至邮箱，10 分钟内有效" if sent_real else "本地开发模式：验证码已生成（请查看页面提示或后端终端）",
        dev_code=code if (settings.EMAIL_DEV_MODE and not sent_real) else None,
    )


async def _verify_and_consume_code(
    db: AsyncSession, email: str, purpose: VerificationPurpose, code: str, ip: str = "unknown"
) -> None:
    enforce_rate_limit(
        f"otp_verify:{purpose.value}:{email}:{ip}",
        limit=8,
        window_seconds=600,
        detail="验证码尝试次数过多，请稍后再试",
    )
    now = datetime.now(timezone.utc)
    expected_hash = hash_token(f"{email}:{purpose.value}:{code.strip()}")
    record = (
        await db.execute(
            select(EmailVerificationCode)
            .where(
                EmailVerificationCode.email == email,
                EmailVerificationCode.purpose == purpose.value,
                EmailVerificationCode.code_hash == expected_hash,
                EmailVerificationCode.used_at.is_(None),
            )
            .order_by(EmailVerificationCode.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=400, detail="验证码错误或已失效")

    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=400, detail="验证码已过期，请重新获取")

    record.used_at = now


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    flags = await get_feature_flags(db)
    if not flags.get("allow_registration", True):
        raise HTTPException(status_code=403, detail="站点当前已暂停新用户注册")

    ip = _client_ip(request)
    sec_cfg = await get_security_config(db)
    check_honeypot(body.website)
    check_ip_blocked(sec_cfg, ip)
    enforce_rate_limit(f"register_ip:{ip}", limit=8, window_seconds=3600, detail="注册过于频繁，请稍后再试")

    email = body.email.lower().strip()
    check_registration_email_policy(sec_cfg, email)
    exists = (await db.execute(select(User.id).where(User.email == email))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="该邮箱已注册")

    await _verify_and_consume_code(db, email, VerificationPurpose.REGISTER, body.code, ip=ip)
    enforce_ip_daily_registration_limit(sec_cfg, ip, consume=True)

    nickname = sanitize_plain_text(body.nickname)[:40]
    if not nickname:
        raise HTTPException(status_code=400, detail="昵称不能为空")

    now = datetime.now(timezone.utc)
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        nickname=nickname,
        role=UserRole.AUTHOR.value,
        is_active=True,
        email_verified_at=now,
    )
    db.add(user)
    await db.flush()
    return await _issue_session(db, response, request, user)


@router.post("/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    email = body.email.lower().strip()
    ip = _client_ip(request)
    enforce_rate_limit(f"login_ip:{ip}", limit=15, window_seconds=300, detail="登录请求过于频繁")

    fail_key = f"login_fail:{email}"
    allowed, retry_after = limiter.check_only(fail_key, limit=6, window_seconds=600)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"该账号连续密码错误次数过多，请约 {retry_after} 秒后再试",
            headers={"Retry-After": str(retry_after)},
        )

    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user:
        # Constant-time dummy check to mitigate email timing enumeration
        verify_password(body.password, _DUMMY_PASSWORD_HASH)
        limiter.hit(fail_key, limit=6, window_seconds=600)
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    if not verify_password(body.password, user.password_hash):
        limiter.hit(fail_key, limit=6, window_seconds=600)
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="该账号已被停用，请联系管理员")

    # Seamlessly upgrade migrated WordPress password hashes ($P$ / $wp$ / bcrypt) to Argon2 on first login
    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    limiter.clear(fail_key)
    return await _issue_session(db, response, request, user)


@router.post("/refresh", response_model=AuthResponse)
async def refresh_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(status_code=401, detail="登录状态已过期，请重新登录")

    now = datetime.now(timezone.utc)
    token_row = (
        await db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_token(raw_refresh),
                RefreshToken.revoked_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not token_row:
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="登录状态无效")

    exp = token_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="登录状态已过期")

    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        clear_auth_cookies(response)
        raise HTTPException(status_code=403, detail="账号不可用")

    # Rotate refresh token
    token_row.revoked_at = now
    return await _issue_session(db, response, request, user)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_refresh:
        token_row = (
            await db.execute(
                select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh))
            )
        ).scalar_one_or_none()
        if token_row:
            token_row.revoked_at = datetime.now(timezone.utc)
            await db.commit()
    clear_auth_cookies(response)
    return {"message": "已退出登录"}


@router.post("/reset-password")
async def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    ip = _client_ip(request)
    enforce_rate_limit(f"reset_ip:{ip}", limit=10, window_seconds=600, detail="密码重置请求过于频繁")
    email = body.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="未找到该邮箱对应的账号")

    await _verify_and_consume_code(db, email, VerificationPurpose.RESET_PASSWORD, body.code, ip=ip)
    user.password_hash = hash_password(body.new_password)

    # Revoke all existing refresh tokens
    now = datetime.now(timezone.utc)
    tokens = (
        await db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
    ).scalars().all()
    for t in tokens:
        t.revoked_at = now

    await db.commit()
    return {"message": "密码已重置，请使用新密码登录"}


@router.get("/session")
async def get_session(user: User | None = Depends(get_current_user_optional)):
    """Quiet session probe returning HTTP 200 for both guests and signed-in users."""
    return {
        "authenticated": user is not None,
        "user": UserMe.model_validate(user) if user else None,
    }


@router.get("/me", response_model=UserMe)
async def get_me(user: User = Depends(get_current_user)):
    return UserMe.model_validate(user)


@router.patch("/me", response_model=UserMe)
async def update_me(
    body: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.nickname is not None:
        clean = sanitize_plain_text(body.nickname)[:40]
        if not clean:
            raise HTTPException(status_code=400, detail="昵称不能为空")
        user.nickname = clean
    if body.bio is not None:
        user.bio = sanitize_plain_text(body.bio)[:300]
    if body.avatar_url is not None:
        raw_av = body.avatar_url.strip()
        user.avatar_url = sanitize_safe_url(raw_av, allow_relative=True, max_len=500) if raw_av else None
    await db.commit()
    await db.refresh(user)
    return UserMe.model_validate(user)


@router.post("/me/avatar")
async def upload_my_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_rate_limit(f"avatar_upload:{user.id}", limit=15, window_seconds=300, detail="上传头像过于频繁，请稍后再试")
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持上传 PNG / JPG / WebP 图片")

    raw = await file.read()
    if len(raw) > 3 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="头像图片不能超过 3MB")

    try:
        img = Image.open(BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (256, 256), method=Image.Resampling.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="WEBP", quality=88, method=4)
        webp_bytes = buf.getvalue()
    except Exception:
        raise HTTPException(status_code=400, detail="无法解析该图片文件，请换一张 JPG/PNG/WebP 图片")

    rel_dir, filename = generate_dated_upload_target("avatars", "webp")
    stored = await save_image_dual(db, subdir=rel_dir, filename=filename, data=webp_bytes, content_type="image/webp")
    user.avatar_url = stored["url"]
    await db.commit()
    await db.refresh(user)
    return {"url": stored["url"], "user": UserMe.model_validate(user)}


@router.post("/change-password")
async def change_my_password(
    body: ChangePasswordRequest,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_rate_limit(f"change_pw:{user.id}", limit=10, window_seconds=600, detail="修改密码操作过于频繁，请稍后再试")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(body.new_password)

    # Revoke all existing sessions across devices, then re-issue a fresh session for current device
    tokens = (
        await db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
    ).scalars().all()
    for t in tokens:
        t.revoked_at = now

    await _issue_session(db, response, request, user)
    return {"message": "密码修改成功，其他设备已自动下线"}


@router.post("/change-email/send-code", response_model=SendCodeResponse)
async def send_change_email_code(
    body: ChangeEmailSendCodeRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ip = _client_ip(request)
    sec_cfg = await get_security_config(db)
    check_ip_blocked(sec_cfg, ip)
    enforce_rate_limit(f"change_email_user:{user.id}", limit=8, window_seconds=3600, detail="换绑验证码请求过于频繁，请稍后再试")

    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")

    new_email = body.new_email.lower().strip()
    if new_email == user.email.lower():
        raise HTTPException(status_code=400, detail="新邮箱不能与当前绑定邮箱相同")

    check_registration_email_policy(sec_cfg, new_email)

    conflict = (await db.execute(select(User.id).where(User.email == new_email))).scalar_one_or_none()
    if conflict:
        raise HTTPException(status_code=409, detail="该邮箱已被其他账号使用")

    now = datetime.now(timezone.utc)
    one_min_ago = now - timedelta(seconds=60)
    recent = (
        await db.execute(
            select(EmailVerificationCode.id)
            .where(
                EmailVerificationCode.email == new_email,
                EmailVerificationCode.purpose == VerificationPurpose.CHANGE_EMAIL.value,
                EmailVerificationCode.created_at >= one_min_ago,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if recent:
        raise HTTPException(status_code=429, detail="发送过于频繁，请 60 秒后再试")

    code = generate_otp_code(6)
    db.add(
        EmailVerificationCode(
            email=new_email,
            purpose=VerificationPurpose.CHANGE_EMAIL.value,
            code_hash=hash_token(f"{new_email}:{VerificationPurpose.CHANGE_EMAIL.value}:{code}"),
            ip_address=ip,
            expires_at=now + timedelta(minutes=10),
        )
    )
    await db.commit()

    sent_real = await send_verification_email(db, new_email, code, VerificationPurpose.CHANGE_EMAIL.value)
    return SendCodeResponse(
        message="验证码已发送至新邮箱，10 分钟内有效" if sent_real else "本地开发模式：换绑验证码已生成（请查看页面提示或后端终端）",
        dev_code=code if (settings.EMAIL_DEV_MODE and not sent_real) else None,
    )


@router.post("/change-email/confirm", response_model=UserMe)
async def confirm_change_email(
    body: ChangeEmailConfirmRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ip = _client_ip(request)
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")

    new_email = body.new_email.lower().strip()
    if new_email == user.email.lower():
        raise HTTPException(status_code=400, detail="新邮箱不能与当前绑定邮箱相同")

    conflict = (await db.execute(select(User.id).where(User.email == new_email, User.id != user.id))).scalar_one_or_none()
    if conflict:
        raise HTTPException(status_code=409, detail="该邮箱已被其他账号使用")

    await _verify_and_consume_code(db, new_email, VerificationPurpose.CHANGE_EMAIL, body.code, ip=ip)

    now = datetime.now(timezone.utc)
    user.email = new_email
    user.email_verified_at = now
    await db.commit()
    await db.refresh(user)
    return UserMe.model_validate(user)


@router.get("/sessions", response_model=list[UserSessionOut])
async def list_my_sessions(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    current_hash = hash_token(raw_refresh) if raw_refresh else None

    rows = (
        await db.execute(
            select(RefreshToken)
            .where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
            .order_by(desc(RefreshToken.created_at))
            .limit(20)
        )
    ).scalars().all()

    return [
        UserSessionOut(
            id=r.id,
            user_agent=r.user_agent,
            ip_address=r.ip_address,
            created_at=r.created_at,
            expires_at=r.expires_at,
            is_current=bool(current_hash and r.token_hash == current_hash),
        )
        for r in rows
    ]


@router.post("/sessions/revoke-others")
async def revoke_other_sessions(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    current_hash = hash_token(raw_refresh) if raw_refresh else None

    stmt = select(RefreshToken).where(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None),
        RefreshToken.expires_at > now,
    )
    if current_hash:
        stmt = stmt.where(RefreshToken.token_hash != current_hash)

    rows = (await db.execute(stmt)).scalars().all()
    for r in rows:
        r.revoked_at = now
    await db.commit()
    return {"message": f"已安全退出其他 {len(rows)} 台登录设备", "revoked_count": len(rows)}
