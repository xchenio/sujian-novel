import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Response
from pwdlib import PasswordHash

from app.core.config import settings

password_hasher = PasswordHash.recommended()

ACCESS_COOKIE_NAME = "sujian_access"
REFRESH_COOKIE_NAME = "sujian_refresh"

_WP_ITOA64 = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def _wp_encode64(raw: bytes, count: int) -> str:
    out: list[str] = []
    i = 0
    while i < count:
        value = raw[i]
        i += 1
        out.append(_WP_ITOA64[value & 0x3F])
        if i < count:
            value |= raw[i] << 8
        out.append(_WP_ITOA64[(value >> 6) & 0x3F])
        if i >= count:
            break
        i += 1
        if i < count:
            value |= raw[i] << 16
        out.append(_WP_ITOA64[(value >> 12) & 0x3F])
        if i >= count:
            break
        i += 1
        out.append(_WP_ITOA64[(value >> 18) & 0x3F])
    return "".join(out)


def _verify_wp_phpass(password: str, hashed: str) -> bool:
    """Verify legacy WordPress phpass ($P$ / $H$) password hashes."""
    if len(hashed) != 34 or hashed[:3] not in ("$P$", "$H$"):
        return False
    count_log2 = _WP_ITOA64.find(hashed[3])
    if count_log2 < 7 or count_log2 > 30:
        return False
    count = 1 << count_log2
    salt = hashed[4:12].encode("utf-8")
    pw_bytes = password.encode("utf-8")
    digest = hashlib.md5(salt + pw_bytes).digest()
    for _ in range(count):
        digest = hashlib.md5(digest + pw_bytes).digest()
    computed = hashed[:12] + _wp_encode64(digest, 16)
    return hmac.compare_digest(computed, hashed)


def _verify_wp_bcrypt(password: str, hashed: str) -> bool:
    """Verify WordPress 6.8+ ($wp$2y$ HMAC-SHA384 pre-hashed bcrypt) and vanilla bcrypt ($2y$/$2b$/$2a$)."""
    if hashed.startswith("$wp$"):
        raw_bcrypt = hashed[3:].encode("ascii")
        # WordPress 6.8 hashes trim($password) with HMAC-SHA384 key 'wp-sha384' + base64
        for candidate in (password, password.strip()):
            pre = base64.b64encode(hmac.new(b"wp-sha384", candidate.encode("utf-8"), hashlib.sha384).digest())
            if bcrypt.checkpw(pre, raw_bcrypt):
                return True
        return False
    return bcrypt.checkpw(password.encode("utf-8")[:72], hashed.encode("ascii"))


def is_legacy_wp_hash(hashed: str | None) -> bool:
    return bool(hashed and hashed.startswith(("$P$", "$H$", "$wp$", "$2y$", "$2b$", "$2a$")))


def needs_password_rehash(hashed: str | None) -> bool:
    """True when hash is a migrated WordPress hash and should be upgraded to Argon2 on login."""
    return is_legacy_wp_hash(hashed)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        if hashed.startswith(("$P$", "$H$")):
            return _verify_wp_phpass(password, hashed)
        if hashed.startswith(("$wp$", "$2y$", "$2b$", "$2a$")):
            return _verify_wp_bcrypt(password, hashed)
        return password_hasher.verify(password, hashed)
    except Exception:
        return False


def hash_token(raw: str) -> str:
    return hashlib.sha256(f"{settings.JWT_SECRET_KEY}:{raw}".encode("utf-8")).hexdigest()


def generate_otp_code(length: int = 6) -> str:
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def create_access_token(user_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("type") != "access":
            return None
        return payload
    except jwt.PyJWTError:
        return None


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")
