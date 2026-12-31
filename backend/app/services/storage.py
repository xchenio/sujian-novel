import asyncio
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
from pathlib import Path
import secrets
import string
import time
from urllib.parse import urlparse
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.sanitizer import sanitize_safe_url
from app.models import SiteSetting
from app.services.quote_client import _validate_public_http_url

logger = logging.getLogger(__name__)

QINIU_REGION_ENDPOINTS: dict[str, str] = {
    "z0": "https://up.qiniup.com",
    "cn-east-2": "https://up-cn-east-2.qiniup.com",
    "z1": "https://up-z1.qiniup.com",
    "z2": "https://up-z2.qiniup.com",
    "na0": "https://up-na0.qiniup.com",
    "as0": "https://up-as0.qiniup.com",
}

DEFAULT_STORAGE_CONFIG: dict = {
    "qiniu_enabled": False,
    "qiniu_access_key": "",
    "qiniu_secret_key": "",
    "qiniu_bucket": "",
    "qiniu_domain": "",
    "qiniu_region": "z0",
    "qiniu_upload_host": "",
    "qiniu_key_prefix": "",
    "qiniu_style_suffix": "",
}

# 1x1 transparent WebP binary (used for end-to-end upload + CDN readback test)
_TINY_WEBP_BYTES = base64.b64decode(
    "UklGRh4AAABXRUJQVlA4TBEAAAAvAAAAAAfQ//73v/+BiOh/AAA="
)


_CN_TZ = timezone(timedelta(hours=8))


def generate_dated_upload_target(category_dir: str, ext: str = "webp") -> tuple[str, str]:
    """Generate date-partitioned subdir ('covers/2026/12/21') and filename ('20261221asdfgh.webp')."""
    now = datetime.now(_CN_TZ)
    y, m, d = now.strftime("%Y"), now.strftime("%m"), now.strftime("%d")
    ymd = f"{y}{m}{d}"
    clean_cat = category_dir.strip("/\\")
    rel_dir = f"{clean_cat}/{y}/{m}/{d}"
    disk_dir = settings.upload_path.joinpath(*rel_dir.split("/"))
    clean_ext = ext.lstrip(".").lower() or "webp"

    for _ in range(10):
        rand6 = "".join(secrets.choice(string.ascii_lowercase) for _ in range(6))
        filename = f"{ymd}{rand6}.{clean_ext}"
        if not (disk_dir / filename).exists():
            return rel_dir, filename

    rand8 = "".join(secrets.choice(string.ascii_lowercase) for _ in range(8))
    return rel_dir, f"{ymd}{rand8}.{clean_ext}"


def normalize_key_prefix(raw: str | None) -> str:
    cleaned = (raw or "").strip().strip("/")
    cleaned = cleaned.replace("\\", "/").replace("..", "")
    return f"{cleaned}/" if cleaned else ""


def normalize_domain(raw: str | None) -> str:
    safe = sanitize_safe_url(raw, allow_relative=False, max_len=240)
    return (safe or "").rstrip("/")


def resolve_upload_host(cfg: dict) -> str:
    region = str(cfg.get("qiniu_region") or "z0").strip()
    if region == "custom":
        custom = normalize_domain(str(cfg.get("qiniu_upload_host") or ""))
        return custom
    return QINIU_REGION_ENDPOINTS.get(region, QINIU_REGION_ENDPOINTS["z0"])


async def get_storage_config(db: AsyncSession) -> dict:
    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "storage"))).scalar_one_or_none()
    cfg = dict(DEFAULT_STORAGE_CONFIG)
    if row and isinstance(row.value, dict):
        cfg.update(row.value)
    cfg["qiniu_enabled"] = bool(cfg.get("qiniu_enabled", False))
    cfg["qiniu_domain"] = normalize_domain(str(cfg.get("qiniu_domain") or ""))
    cfg["qiniu_key_prefix"] = normalize_key_prefix(str(cfg.get("qiniu_key_prefix") or ""))
    cfg["qiniu_style_suffix"] = str(cfg.get("qiniu_style_suffix") or "").strip()[:80]
    cfg["qiniu_region"] = str(cfg.get("qiniu_region") or "z0").strip()
    cfg["qiniu_upload_host"] = normalize_domain(str(cfg.get("qiniu_upload_host") or ""))
    return cfg


async def get_public_storage_config(db: AsyncSession) -> dict:
    """Return ONLY non-secret public CDN routing settings for the frontend."""
    cfg = await get_storage_config(db)
    ready = bool(cfg["qiniu_enabled"] and cfg["qiniu_domain"])
    return {
        "qiniu_enabled": ready,
        "qiniu_domain": cfg["qiniu_domain"] if ready else "",
        "qiniu_key_prefix": cfg["qiniu_key_prefix"] if ready else "",
        "qiniu_style_suffix": cfg["qiniu_style_suffix"] if ready else "",
    }


def is_qiniu_upload_ready(cfg: dict) -> bool:
    return bool(
        cfg.get("qiniu_enabled")
        and str(cfg.get("qiniu_access_key") or "").strip()
        and str(cfg.get("qiniu_secret_key") or "").strip()
        and str(cfg.get("qiniu_bucket") or "").strip()
        and str(cfg.get("qiniu_domain") or "").strip()
        and resolve_upload_host(cfg)
    )


def make_qiniu_upload_token(access_key: str, secret_key: str, bucket: str, key: str, ttl_seconds: int = 3600) -> str:
    """Generate official Qiniu Kodo Upload Token (HMAC-SHA1 + URL-safe Base64)."""
    policy = {
        "scope": f"{bucket}:{key}",
        "deadline": int(time.time()) + ttl_seconds,
    }
    policy_json = json.dumps(policy, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    encoded_policy = base64.urlsafe_b64encode(policy_json).decode("ascii")
    digest = hmac.new(secret_key.encode("utf-8"), encoded_policy.encode("ascii"), hashlib.sha1).digest()
    encoded_sign = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"{access_key}:{encoded_sign}:{encoded_policy}"


def build_qiniu_object_key(cfg: dict, rel_upload_path: str) -> str:
    """Convert '/uploads/covers/a.webp' or 'covers/a.webp' into Qiniu object key."""
    clean_rel = rel_upload_path.lstrip("/")
    if clean_rel.startswith("uploads/"):
        clean_rel = clean_rel[len("uploads/"):]
    prefix = normalize_key_prefix(cfg.get("qiniu_key_prefix"))
    return f"{prefix}{clean_rel}"


def build_qiniu_public_url(cfg: dict, key: str) -> str:
    domain = normalize_domain(cfg.get("qiniu_domain"))
    suffix = str(cfg.get("qiniu_style_suffix") or "").strip()
    return f"{domain}/{key.lstrip('/')}{suffix}"


async def upload_bytes_to_qiniu(
    cfg: dict,
    *,
    key: str,
    data: bytes,
    filename: str,
    content_type: str = "image/webp",
    timeout_sec: float = 10.0,
) -> tuple[bool, str | None, int]:
    """Upload raw bytes to Qiniu Kodo. Returns (ok, error_message, latency_ms)."""
    ak = str(cfg.get("qiniu_access_key") or "").strip()
    sk = str(cfg.get("qiniu_secret_key") or "").strip()
    bucket = str(cfg.get("qiniu_bucket") or "").strip()
    upload_host = resolve_upload_host(cfg)
    if not (ak and sk and bucket and upload_host):
        return False, "七牛云 AK / SK / Bucket 或上传域名未填写完整", 0

    err_host = _validate_public_http_url(upload_host)
    if err_host:
        return False, f"上传域名校验未通过：{err_host}", 0

    token = make_qiniu_upload_token(ak, sk, bucket, key)
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=timeout_sec, follow_redirects=False) as client:
            resp = await asyncio.wait_for(
                client.post(
                    upload_host,
                    data={"token": token, "key": key},
                    files={"file": (filename, data, content_type)},
                ),
                timeout=timeout_sec,
            )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        if 200 <= resp.status_code < 300:
            return True, None, latency_ms
        try:
            body_err = resp.json().get("error") or resp.text[:160]
        except Exception:
            body_err = resp.text[:160]
        return False, f"七牛云返回 HTTP {resp.status_code}: {body_err}", latency_ms
    except (asyncio.TimeoutError, httpx.TimeoutException):
        return False, f"七牛云上传超时（>{int(timeout_sec)}s）", int((time.perf_counter() - t0) * 1000)
    except Exception as exc:
        return False, f"七牛云连接异常：{type(exc).__name__}", int((time.perf_counter() - t0) * 1000)


async def delete_qiniu_object(
    cfg: dict,
    *,
    key: str,
    bucket: str | None = None,
    timeout_sec: float = 10.0,
) -> tuple[bool, str | None]:
    """Delete an object from Qiniu Kodo using QBox HMAC-SHA1 Authorization."""
    ak = str(cfg.get("qiniu_access_key") or "").strip()
    sk = str(cfg.get("qiniu_secret_key") or "").strip()
    target_bucket = (bucket or str(cfg.get("qiniu_bucket") or "")).strip()
    if not (ak and sk and target_bucket and key):
        return False, "七牛云 AK / SK / Bucket 缺失"

    entry = f"{target_bucket}:{key.lstrip('/')}".encode("utf-8")
    encoded_entry = base64.urlsafe_b64encode(entry).decode("ascii")
    path = f"/delete/{encoded_entry}"
    signing_str = f"{path}\n".encode("utf-8")
    digest = hmac.new(sk.encode("utf-8"), signing_str, hashlib.sha1).digest()
    encoded_sign = base64.urlsafe_b64encode(digest).decode("ascii")
    headers = {"Authorization": f"QBox {ak}:{encoded_sign}"}

    try:
        async with httpx.AsyncClient(timeout=timeout_sec, follow_redirects=False) as client:
            resp = await asyncio.wait_for(
                client.post(f"https://rs.qiniuapi.com{path}", headers=headers),
                timeout=timeout_sec,
            )
        # 200 deleted, 612 file already doesn't exist
        if resp.status_code in (200, 612):
            return True, None
        return False, f"七牛云删除返回 HTTP {resp.status_code}: {resp.text[:140]}"
    except Exception as exc:
        return False, f"七牛云删除异常：{type(exc).__name__}"


async def save_image_dual(
    db: AsyncSession,
    *,
    subdir: str,
    filename: str,
    data: bytes,
    content_type: str = "image/webp",
) -> dict:
    """Always persist locally FIRST, then mirror to Qiniu Cloud if enabled. Never fails upload if Qiniu is down."""
    clean_subdir = "/".join(part for part in subdir.replace("\\", "/").split("/") if part and part != "..")
    target_dir: Path = settings.upload_path.joinpath(*clean_subdir.split("/"))
    target_dir.mkdir(parents=True, exist_ok=True)
    local_file = target_dir / filename
    local_file.write_bytes(data)

    local_url = f"/uploads/{clean_subdir}/{filename}"
    cfg = await get_storage_config(db)

    if not is_qiniu_upload_ready(cfg):
        return {
            "url": local_url,
            "storage": "local",
            "qiniu_synced": False,
            "cdn_url": None,
        }

    key = build_qiniu_object_key(cfg, local_url)
    ok, err, _latency = await upload_bytes_to_qiniu(
        cfg,
        key=key,
        data=data,
        filename=filename,
        content_type=content_type,
        timeout_sec=8.0,
    )
    if not ok:
        logger.warning("[Qiniu] Dual-write failed for %s (%s); kept local copy safely.", local_url, err)
        return {
            "url": local_url,
            "storage": "local_fallback",
            "qiniu_synced": False,
            "qiniu_error": err,
            "cdn_url": None,
        }

    return {
        "url": local_url,
        "storage": "qiniu+local",
        "qiniu_synced": True,
        "cdn_url": build_qiniu_public_url(cfg, key),
    }


async def test_qiniu_connection(cfg: dict) -> dict:
    """End-to-end probe: upload 1x1 WebP to Qiniu Kodo and verify readback via configured CDN domain."""
    upload_host = resolve_upload_host(cfg)
    domain = normalize_domain(cfg.get("qiniu_domain"))
    if not domain:
        return {
            "ok": False,
            "upload_ok": False,
            "cdn_ok": False,
            "upload_latency_ms": 0,
            "cdn_latency_ms": 0,
            "message": "请先填写七牛云外链加速域名（以 https:// 或 http:// 开头）",
        }
    err_domain = _validate_public_http_url(domain)
    if err_domain:
        return {
            "ok": False,
            "upload_ok": False,
            "cdn_ok": False,
            "upload_latency_ms": 0,
            "cdn_latency_ms": 0,
            "message": f"外链加速域名无效：{err_domain}",
        }

    probe_key = build_qiniu_object_key(cfg, "_health/sujian_probe.webp")
    upload_ok, upload_err, upload_ms = await upload_bytes_to_qiniu(
        cfg,
        key=probe_key,
        data=_TINY_WEBP_BYTES,
        filename="sujian_probe.webp",
        content_type="image/webp",
        timeout_sec=10.0,
    )
    if not upload_ok:
        return {
            "ok": False,
            "upload_ok": False,
            "cdn_ok": False,
            "upload_latency_ms": upload_ms,
            "cdn_latency_ms": 0,
            "upload_host": upload_host,
            "message": f"上传测试失败：{upload_err}",
        }

    probe_url = f"{domain}/{probe_key}?t={int(time.time())}"
    t0 = time.perf_counter()
    cdn_ok = False
    cdn_err = None
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await asyncio.wait_for(client.get(probe_url), timeout=8.0)
        cdn_ms = int((time.perf_counter() - t0) * 1000)
        if 200 <= resp.status_code < 300 and len(resp.content) > 0:
            cdn_ok = True
        else:
            cdn_err = f"外链读取返回 HTTP {resp.status_code}（请检查加速域名是否绑定正确或空间是否为公开读）"
    except (asyncio.TimeoutError, httpx.TimeoutException):
        cdn_ms = int((time.perf_counter() - t0) * 1000)
        cdn_err = "外链域名读取超时（>8s），请检查域名解析与 HTTPS 证书"
    except Exception as exc:
        cdn_ms = int((time.perf_counter() - t0) * 1000)
        cdn_err = f"外链读取失败：{type(exc).__name__}"

    return {
        "ok": upload_ok and cdn_ok,
        "upload_ok": upload_ok,
        "cdn_ok": cdn_ok,
        "upload_latency_ms": upload_ms,
        "cdn_latency_ms": cdn_ms,
        "probe_url": probe_url,
        "message": (
            f"连接测试通过！上传耗时 {upload_ms}ms，CDN 外链读取耗时 {cdn_ms}ms"
            if (upload_ok and cdn_ok)
            else f"上传成功（{upload_ms}ms），但外链读取失败：{cdn_err}"
        ),
    }


async def sync_local_uploads_to_qiniu(db: AsyncSession) -> dict:
    """Push all existing local covers & branding images to Qiniu Cloud."""
    cfg = await get_storage_config(db)
    if not is_qiniu_upload_ready(cfg):
        return {
            "total": 0,
            "synced": 0,
            "failed": 0,
            "errors": ["请先启用并保存完整的七牛云 AK / SK / Bucket / 加速域名配置"],
        }

    allowed_exts = {".webp", ".png", ".jpg", ".jpeg", ".gif"}
    files: list[tuple[str, Path]] = []
    for subdir in ("covers", "branding"):
        d = settings.upload_path / subdir
        if not d.exists():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in allowed_exts:
                rel = p.relative_to(settings.upload_path).as_posix()
                files.append((rel, p))

    synced = 0
    failed = 0
    errors: list[str] = []
    mime_map = {
        ".webp": "image/webp",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
    }

    for rel, path in files:
        try:
            data = path.read_bytes()
        except OSError as exc:
            failed += 1
            errors.append(f"{rel}: 无法读取本地文件 ({exc})")
            continue
        key = build_qiniu_object_key(cfg, rel)
        ok, err, _ms = await upload_bytes_to_qiniu(
            cfg,
            key=key,
            data=data,
            filename=path.name,
            content_type=mime_map.get(path.suffix.lower(), "application/octet-stream"),
            timeout_sec=10.0,
        )
        if ok:
            synced += 1
        else:
            failed += 1
            if len(errors) < 8:
                errors.append(f"{rel}: {err}")

    return {
        "total": len(files),
        "synced": synced,
        "failed": failed,
        "errors": errors,
    }
