import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import ipaddress
import json
import random
import re
import secrets
import time
from urllib.parse import quote as url_quote

from fastapi import HTTPException
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rate_limit import enforce_rate_limit
from app.models import Comment, SiteSetting, User
from app.models.enums import CommentStatus, EXEMPT_REVIEW_ROLES, UserRole

# Built-in commonly abused disposable / throwaway email providers
BUILTIN_DISPOSABLE_DOMAINS: frozenset[str] = frozenset(
    {
        "10minutemail.com",
        "10minutemail.net",
        "10minutemail.org",
        "20minutemail.com",
        "24mail.chacuo.net",
        "027168.com",
        "33mail.com",
        "bccto.me",
        "binkmail.com",
        "burnermail.io",
        "chacuo.net",
        "crazymailing.com",
        "deadaddress.com",
        "discard.email",
        "discardmail.com",
        "disposablemail.com",
        "dispostable.com",
        "dodgit.com",
        "dropmail.me",
        "emailfake.com",
        "emailondeck.com",
        "emltmp.com",
        "fakeinbox.com",
        "fakemail.net",
        "fakemailgenerator.com",
        "filzmail.com",
        "generator.email",
        "getairmail.com",
        "getnada.com",
        "grr.la",
        "guerrillamail.biz",
        "guerrillamail.com",
        "guerrillamail.de",
        "guerrillamail.info",
        "guerrillamail.net",
        "guerrillamail.org",
        "guerrillamailblock.com",
        "harakirimail.com",
        "inboxbear.com",
        "inboxkitten.com",
        "incognitomail.org",
        "jetable.org",
        "linshiyouxiang.net",
        "luxusmail.org",
        "mail-temporaire.fr",
        "mailcatch.com",
        "maildrop.cc",
        "mailforspam.com",
        "mailinator.com",
        "mailinator.net",
        "mailinator.org",
        "mailinator2.com",
        "mailnesia.com",
        "mailnull.com",
        "mailsac.com",
        "mailtemp.info",
        "mailtothis.com",
        "mintemail.com",
        "minuteinbox.com",
        "moakt.cc",
        "moakt.co",
        "moakt.com",
        "mohmal.com",
        "mytemp.email",
        "nada.email",
        "nada.ltd",
        "nowmymail.com",
        "pokemail.net",
        "sharklasers.com",
        "snapmail.cc",
        "spam4.me",
        "spambox.us",
        "spamfree24.org",
        "spamgourmet.com",
        "spaml.de",
        "temp-mail.io",
        "temp-mail.org",
        "temp-mail.ru",
        "tempail.com",
        "tempemail.net",
        "tempinbox.com",
        "tempmail.com",
        "tempmail.de",
        "tempmail.net",
        "tempmail.ninja",
        "tempmail.plus",
        "tempmailaddress.com",
        "tempmailo.com",
        "tempr.email",
        "throwawaymail.com",
        "tmailor.com",
        "tmpmail.net",
        "tmpmail.org",
        "trashmail.at",
        "trashmail.com",
        "trashmail.de",
        "trashmail.me",
        "trashmail.net",
        "trashmail.org",
        "wegwerfmail.de",
        "yopmail.com",
        "yopmail.fr",
        "yopmail.net",
    }
)

COMMON_EMAIL_WHITELIST: list[str] = [
    "qq.com",
    "foxmail.com",
    "163.com",
    "126.com",
    "yeah.net",
    "sina.com",
    "sohu.com",
    "aliyun.com",
    "gmail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "me.com",
    "proton.me",
    "protonmail.com",
]

DEFAULT_SECURITY_CONFIG: dict = {
    "captcha_provider": "math",  # none | math | turnstile
    "captcha_on_register": True,
    "captcha_on_comment": False,
    "turnstile_site_key": "",
    "turnstile_secret_key": "",
    "block_disposable_email": True,
    "email_domain_mode": "blacklist",  # blacklist | whitelist
    "email_domain_list": [],
    "max_registrations_per_ip_day": 3,
    "blocked_keywords": [],
    "comment_block_links": True,
    "comment_block_duplicates": True,
    "comment_new_user_cooldown_minutes": 0,
    "comment_rate_limit_per_min": 6,
    "comment_require_moderation": False,
    "exempt_editors_from_filters": True,
    "blocked_ips": [],
}

# Bounded in-memory replay protection for HMAC-signed SVG math captcha tokens
_USED_CAPTCHA_NONCES: dict[str, float] = {}
_MAX_USED_NONCES = 10_000

_URL_SCHEME_RE = re.compile(r"(?:https?://|ftp://|www\.)", re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(
    r"(?<![A-Za-z0-9@._-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|cn|net|org|io|co|cc|me|tv|xyz|top|vip|shop|site|online|info|biz|app|dev|link|icu|club|win|pro|wang|ren|fun|store|live)\b"
    r"(?:/[^\s]*)?",
    re.IGNORECASE,
)
_WHITESPACE_PUNCT_RE = re.compile(r"[\s\u3000.,!?;:，。！？；：、\"'“”‘’()（）\[\]【】~`\-_]+")


def normalize_string_list(raw: object, *, lower: bool = False, max_items: int = 500, max_item_len: int = 100) -> list[str]:
    items: list[str] = []
    if isinstance(raw, str):
        tokens = re.split(r"[\r\n,，;；]+", raw)
    elif isinstance(raw, list):
        tokens = [str(x) for x in raw]
    else:
        tokens = []

    seen: set[str] = set()
    for tok in tokens:
        val = tok.strip()
        if lower:
            val = val.lower().lstrip("@")
        if not val or len(val) > max_item_len:
            continue
        key = val.lower() if lower else val
        if key in seen:
            continue
        seen.add(key)
        items.append(val)
        if len(items) >= max_items:
            break
    return items


def sanitize_security_config(raw: dict | None, existing: dict | None = None) -> dict:
    cfg = dict(DEFAULT_SECURITY_CONFIG)
    if isinstance(existing, dict):
        cfg.update(existing)
    if isinstance(raw, dict):
        new_secret = str(raw.get("turnstile_secret_key") or "").strip()
        for k, v in raw.items():
            if k in ("turnstile_secret_key", "turnstile_secret_key_set", "builtin_disposable_count"):
                continue
            if k in DEFAULT_SECURITY_CONFIG:
                cfg[k] = v
        if new_secret:
            cfg["turnstile_secret_key"] = new_secret

    provider = str(cfg.get("captcha_provider") or "math").strip().lower()
    if provider not in ("none", "math", "turnstile"):
        provider = "math"
    cfg["captcha_provider"] = provider

    cfg["captcha_on_register"] = bool(cfg.get("captcha_on_register", True))
    cfg["captcha_on_comment"] = bool(cfg.get("captcha_on_comment", False))
    cfg["turnstile_site_key"] = str(cfg.get("turnstile_site_key") or "").strip()[:120]
    cfg["turnstile_secret_key"] = str(cfg.get("turnstile_secret_key") or "").strip()[:160]

    cfg["block_disposable_email"] = bool(cfg.get("block_disposable_email", True))
    domain_mode = str(cfg.get("email_domain_mode") or "blacklist").strip().lower()
    cfg["email_domain_mode"] = domain_mode if domain_mode in ("blacklist", "whitelist") else "blacklist"
    cfg["email_domain_list"] = normalize_string_list(cfg.get("email_domain_list"), lower=True, max_items=300, max_item_len=100)

    try:
        max_reg = int(cfg.get("max_registrations_per_ip_day", 3))
    except (TypeError, ValueError):
        max_reg = 3
    cfg["max_registrations_per_ip_day"] = max(0, min(100, max_reg))

    cfg["blocked_keywords"] = normalize_string_list(cfg.get("blocked_keywords"), lower=False, max_items=1000, max_item_len=80)
    cfg["comment_block_links"] = bool(cfg.get("comment_block_links", True))
    cfg["comment_block_duplicates"] = bool(cfg.get("comment_block_duplicates", True))

    try:
        cooldown = int(cfg.get("comment_new_user_cooldown_minutes", 0))
    except (TypeError, ValueError):
        cooldown = 0
    cfg["comment_new_user_cooldown_minutes"] = max(0, min(10080, cooldown))

    try:
        rate = int(cfg.get("comment_rate_limit_per_min", 6))
    except (TypeError, ValueError):
        rate = 6
    cfg["comment_rate_limit_per_min"] = max(1, min(60, rate))

    cfg["comment_require_moderation"] = bool(cfg.get("comment_require_moderation", False))
    cfg["exempt_editors_from_filters"] = bool(cfg.get("exempt_editors_from_filters", True))
    cfg["blocked_ips"] = normalize_string_list(cfg.get("blocked_ips"), lower=True, max_items=500, max_item_len=64)
    return cfg


async def get_security_config(db: AsyncSession) -> dict:
    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "security"))).scalar_one_or_none()
    stored = dict(row.value or {}) if row and isinstance(row.value, dict) else {}
    return sanitize_security_config(stored)


async def get_public_security_config(db: AsyncSession) -> dict:
    cfg = await get_security_config(db)
    provider = cfg["captcha_provider"]
    if provider == "turnstile" and not (cfg["turnstile_site_key"] and cfg["turnstile_secret_key"]):
        provider = "math"
    return {
        "captcha_provider": provider,
        "captcha_on_register": bool(cfg["captcha_on_register"]),
        "captcha_on_comment": bool(cfg["captcha_on_comment"]),
        "turnstile_site_key": cfg["turnstile_site_key"] if provider == "turnstile" else "",
    }


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _captcha_sign(payload_b64: str) -> str:
    mac = hmac.new(
        f"sujian-captcha:{settings.JWT_SECRET_KEY}".encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64url_encode(mac)


def _prune_used_nonces(now_ts: float) -> None:
    if len(_USED_CAPTCHA_NONCES) <= _MAX_USED_NONCES // 2:
        return
    expired = [k for k, exp in _USED_CAPTCHA_NONCES.items() if exp <= now_ts]
    for k in expired:
        _USED_CAPTCHA_NONCES.pop(k, None)
    if len(_USED_CAPTCHA_NONCES) > _MAX_USED_NONCES:
        for k in list(_USED_CAPTCHA_NONCES.keys())[: len(_USED_CAPTCHA_NONCES) - _MAX_USED_NONCES // 2]:
            _USED_CAPTCHA_NONCES.pop(k, None)


def generate_math_captcha(ttl_seconds: int = 300) -> dict:
    op = random.choice(["+", "+", "-"])
    if op == "+":
        a = random.randint(2, 18)
        b = random.randint(1, 15)
        ans = a + b
        expr = f"{a} + {b} = ?"
    else:
        a = random.randint(8, 25)
        b = random.randint(1, a - 1)
        ans = a - b
        expr = f"{a} - {b} = ?"

    nonce = secrets.token_urlsafe(10)
    exp = int(time.time()) + ttl_seconds
    ans_hash = hashlib.sha256(f"{nonce}:{ans}".encode("utf-8")).hexdigest()[:24]
    payload = {"n": nonce, "h": ans_hash, "e": exp}
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    token = f"{payload_b64}.{_captcha_sign(payload_b64)}"

    # Render clean warm-paper editorial SVG with gentle noise lines & subtle per-char rotation
    w, h = 136, 42
    bg = "#f8f5ef"
    palette = ["#2b2623", "#443d37", "#7c4a2d", "#2f5d50"]
    noise_lines = []
    for _ in range(4):
        x1, y1 = random.randint(2, 35), random.randint(4, h - 4)
        cx, cy = random.randint(45, 90), random.randint(2, h - 2)
        x2, y2 = random.randint(98, w - 2), random.randint(4, h - 4)
        col = random.choice(["#d6cdc0", "#cfc4b4", "#c9bfb0"])
        noise_lines.append(
            f'<path d="M {x1} {y1} Q {cx} {cy} {x2} {y2}" stroke="{col}" stroke-width="1.2" fill="none" opacity="0.75"/>'
        )
    dots = []
    for _ in range(14):
        dx, dy = random.randint(6, w - 6), random.randint(5, h - 5)
        dr = random.choice(["0.9", "1.2", "1.5"])
        dots.append(f'<circle cx="{dx}" cy="{dy}" r="{dr}" fill="#bfb4a4" opacity="0.65"/>')

    chars_svg = []
    tokens = expr.split(" ")
    x_cursor = 14
    for tok in tokens:
        rot = random.randint(-9, 9)
        y_pos = 27 + random.randint(-2, 2)
        color = random.choice(palette)
        chars_svg.append(
            f'<text x="{x_cursor}" y="{y_pos}" fill="{color}" font-family="Georgia,serif" '
            f'font-size="18" font-weight="700" transform="rotate({rot} {x_cursor + 6} {y_pos})">{tok}</text>'
        )
        x_cursor += 23 if len(tok) > 1 else 20

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<rect width="{w}" height="{h}" rx="10" fill="{bg}"/>'
        f'{"".join(noise_lines)}{"".join(dots)}{"".join(chars_svg)}'
        f"</svg>"
    )
    return {
        "token": token,
        "svg_data_uri": f"data:image/svg+xml;utf8,{url_quote(svg)}",
        "expires_in": ttl_seconds,
    }


def verify_math_captcha(token: str | None, answer: str | None) -> None:
    if not token or not answer or not str(answer).strip():
        raise HTTPException(status_code=400, detail="请先完成算术图形验证码")

    parts = str(token).strip().split(".")
    if len(parts) != 2:
        raise HTTPException(status_code=400, detail="图形验证码无效，请刷新重试")
    payload_b64, sig = parts
    expected_sig = _captcha_sign(payload_b64)
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=400, detail="图形验证码校验失败，请刷新重试")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        nonce = str(payload["n"])
        expected_hash = str(payload["h"])
        exp = float(payload["e"])
    except Exception:
        raise HTTPException(status_code=400, detail="图形验证码无效，请刷新重试")

    now_ts = time.time()
    if exp < now_ts:
        raise HTTPException(status_code=400, detail="图形验证码已过期，请点击图片刷新")

    _prune_used_nonces(now_ts)
    if nonce in _USED_CAPTCHA_NONCES:
        raise HTTPException(status_code=400, detail="图形验证码已使用，请点击图片刷新")

    clean_ans = str(answer).strip()
    actual_hash = hashlib.sha256(f"{nonce}:{clean_ans}".encode("utf-8")).hexdigest()[:24]
    if not hmac.compare_digest(actual_hash, expected_hash):
        raise HTTPException(status_code=400, detail="算术验证码结果错误，请重新输入")

    _USED_CAPTCHA_NONCES[nonce] = exp


async def verify_turnstile_token(secret_key: str, token: str | None, remote_ip: str | None) -> None:
    if not token or not str(token).strip():
        raise HTTPException(status_code=400, detail="请先完成人机安全验证")
    if not secret_key:
        raise HTTPException(status_code=503, detail="站点 Turnstile 密钥未配置，请联系管理员")

    data = {"secret": secret_key, "response": str(token).strip()}
    if remote_ip and remote_ip not in ("unknown", "127.0.0.1", "::1"):
        data["remoteip"] = remote_ip

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post("https://challenges.cloudflare.com/turnstile/v0/siteverify", data=data)
            res = resp.json()
    except Exception:
        raise HTTPException(status_code=503, detail="人机验证服务暂时不可达，请稍后再试")

    if not res.get("success"):
        raise HTTPException(status_code=400, detail="人机安全验证未通过，请刷新重试")


async def verify_human_challenge(
    cfg: dict,
    *,
    scene: str,
    captcha_token: str | None,
    captcha_answer: str | None,
    ip: str,
) -> None:
    if scene == "register" and not cfg.get("captcha_on_register", True):
        return
    if scene == "comment" and not cfg.get("captcha_on_comment", False):
        return

    provider = cfg.get("captcha_provider", "math")
    if provider == "none":
        return
    if provider == "turnstile":
        if cfg.get("turnstile_site_key") and cfg.get("turnstile_secret_key"):
            await verify_turnstile_token(cfg["turnstile_secret_key"], captcha_token, ip)
            return
        # Fallback cleanly to math if turnstile keys incomplete
        verify_math_captcha(captcha_token, captcha_answer)
        return
    verify_math_captcha(captcha_token, captcha_answer)


def check_honeypot(website: str | None) -> None:
    if website is not None and str(website).strip() != "":
        raise HTTPException(status_code=400, detail="请求异常，请刷新页面后重试")


def check_ip_blocked(cfg: dict, ip: str) -> None:
    blocked = cfg.get("blocked_ips") or []
    if not blocked or not ip or ip == "unknown":
        return
    try:
        client_addr = ipaddress.ip_address(ip)
    except ValueError:
        if ip.lower() in blocked:
            raise HTTPException(status_code=403, detail="当前网络环境受限，暂时无法执行此操作")
        return

    for entry in blocked:
        try:
            if "/" in entry:
                if client_addr in ipaddress.ip_network(entry, strict=False):
                    raise HTTPException(status_code=403, detail="当前网络环境受限，暂时无法执行此操作")
            else:
                if client_addr == ipaddress.ip_address(entry):
                    raise HTTPException(status_code=403, detail="当前网络环境受限，暂时无法执行此操作")
        except ValueError:
            continue


def _domain_matches(domain: str, rule: str) -> bool:
    return domain == rule or domain.endswith(f".{rule}")


def check_registration_email_policy(cfg: dict, email: str) -> None:
    if "@" not in email:
        raise HTTPException(status_code=400, detail="邮箱格式不正确")
    domain = email.rsplit("@", 1)[1].strip().lower()

    if cfg.get("block_disposable_email", True):
        for bad in BUILTIN_DISPOSABLE_DOMAINS:
            if _domain_matches(domain, bad):
                raise HTTPException(status_code=400, detail="暂不支持使用一次性临时邮箱注册，请更换常用邮箱")

    mode = cfg.get("email_domain_mode", "blacklist")
    custom_list = [d.lower() for d in (cfg.get("email_domain_list") or []) if d]
    if not custom_list:
        return

    if mode == "whitelist":
        if not any(_domain_matches(domain, allowed) for allowed in custom_list):
            raise HTTPException(status_code=400, detail="当前站点仅支持常用主流邮箱注册，请更换其他邮箱")
    else:
        if any(_domain_matches(domain, blocked) for blocked in custom_list):
            raise HTTPException(status_code=400, detail="该邮箱域名暂不支持注册，请更换其他常用邮箱")


def enforce_ip_daily_registration_limit(cfg: dict, ip: str, *, consume: bool) -> None:
    max_per_day = int(cfg.get("max_registrations_per_ip_day") or 0)
    if max_per_day <= 0:
        return
    key = f"reg_day_ip:{ip}"
    if consume:
        enforce_rate_limit(
            key,
            limit=max_per_day,
            window_seconds=86400,
            detail=f"当前网络今日注册账号数量已达上限（每日最多 {max_per_day} 个），请明日再试",
        )
    else:
        from app.core.rate_limit import limiter

        allowed, _ = limiter.check_only(key, limit=max_per_day, window_seconds=86400)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail=f"当前网络今日注册账号数量已达上限（每日最多 {max_per_day} 个），请明日再试",
            )


def _normalize_for_duplicate(text: str) -> str:
    return _WHITESPACE_PUNCT_RE.sub("", text).lower()


async def enforce_comment_anti_spam(
    db: AsyncSession,
    cfg: dict,
    *,
    user: User,
    ip: str,
    clean_content: str,
    captcha_token: str | None,
    captcha_answer: str | None,
    website: str | None,
) -> str:
    """Validate anti-spam controls for comment creation and return resulting CommentStatus value."""
    check_honeypot(website)
    check_ip_blocked(cfg, ip)

    role = UserRole(user.role)
    is_exempt = bool(cfg.get("exempt_editors_from_filters", True)) and role in EXEMPT_REVIEW_ROLES

    if not is_exempt:
        await verify_human_challenge(
            cfg,
            scene="comment",
            captcha_token=captcha_token,
            captcha_answer=captcha_answer,
            ip=ip,
        )

    rate_limit_min = max(1, min(60, int(cfg.get("comment_rate_limit_per_min") or 6)))
    if not is_exempt:
        enforce_rate_limit(
            f"comment_user:{user.id}",
            limit=rate_limit_min,
            window_seconds=60,
            detail=f"评论发表过于频繁（每分钟最多 {rate_limit_min} 条）",
        )
        enforce_rate_limit(
            f"comment_ip:{ip}",
            limit=max(20, rate_limit_min * 4),
            window_seconds=300,
            detail="当前网络评论过于频繁，请稍后再试",
        )

    # New-account comment cooldown
    cooldown_min = int(cfg.get("comment_new_user_cooldown_minutes") or 0)
    if not is_exempt and cooldown_min > 0 and user.created_at:
        created = user.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        elapsed_sec = (datetime.now(timezone.utc) - created).total_seconds()
        remain_sec = cooldown_min * 60 - elapsed_sec
        if remain_sec > 0:
            remain_min = max(1, int((remain_sec + 59) // 60))
            raise HTTPException(
                status_code=403,
                detail=f"新注册账号需等待 {cooldown_min} 分钟后方可发表评论，约 {remain_min} 分钟后可正常互动",
            )

    # Blocked keywords check
    if not is_exempt:
        keywords = cfg.get("blocked_keywords") or []
        lowered = clean_content.lower()
        for kw in keywords:
            if kw and kw.lower() in lowered:
                raise HTTPException(status_code=400, detail="评论内容包含受限词或广告信息，请调整后再发表")

    # External URL links check
    if not is_exempt and cfg.get("comment_block_links", True):
        if _URL_SCHEME_RE.search(clean_content) or _BARE_DOMAIN_RE.search(clean_content):
            raise HTTPException(status_code=400, detail="为防止广告引流，评论暂不支持包含外部网址链接")

    # Duplicate spam check within 10 minutes
    if not is_exempt and cfg.get("comment_block_duplicates", True):
        norm_new = _normalize_for_duplicate(clean_content)
        if len(norm_new) >= 4:
            ten_min_ago = datetime.now(timezone.utc) - timedelta(minutes=10)
            recent_contents = (
                await db.execute(
                    select(Comment.content)
                    .where(
                        Comment.user_id == user.id,
                        Comment.created_at >= ten_min_ago,
                        Comment.status != CommentStatus.DELETED.value,
                    )
                    .order_by(Comment.created_at.desc())
                    .limit(10)
                )
            ).scalars().all()
            for old_txt in recent_contents:
                if _normalize_for_duplicate(old_txt or "") == norm_new:
                    raise HTTPException(status_code=429, detail="请勿在短时间内重复发送相同内容的评论")

    # Emergency moderation mode
    if not is_exempt and cfg.get("comment_require_moderation", False):
        return CommentStatus.PENDING.value

    return CommentStatus.VISIBLE.value
