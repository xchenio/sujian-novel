import asyncio
from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
import time
from urllib.parse import unquote, urlparse

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.base import Base
from app.db.session import AsyncSessionLocal
from app.models import SiteSetting
from app.services.storage import (
    delete_qiniu_object,
    get_storage_config,
    normalize_key_prefix,
    resolve_upload_host,
    upload_bytes_to_qiniu,
)

logger = logging.getLogger("sujian.backup")

_CN_TZ = timezone(timedelta(hours=8))
_BACKUP_FILENAME_RE = re.compile(r"^sujian_backup_\d{8}_\d{6}_[a-z0-9]{6,20}\.tar\.gz$")
_TIME_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

DEFAULT_BACKUP_CONFIG: dict = {
    "enabled": False,
    "target": "local",  # local | qiniu | both
    "schedule_frequency": "daily",  # daily | weekly | interval_hours
    "schedule_time": "03:00",  # Beijing time HH:MM
    "schedule_weekday": 0,  # 0=Monday .. 6=Sunday
    "interval_hours": 24,
    "include_uploads": True,
    "retention_count": 7,
    "qiniu_backup_bucket": "",  # Optional dedicated private bucket (recommended); blank falls back to storage bucket
    "qiniu_prefix": "backups/sujian",
    "last_run_at": None,
    "last_status": None,
    "last_message": "",
    "last_filename": "",
    "history": [],
}

_BACKUP_RUN_LOCK = asyncio.Lock()


def is_valid_backup_filename(filename: str) -> bool:
    return bool(filename and _BACKUP_FILENAME_RE.match(filename))


def sanitize_backup_config(raw: dict | None, existing: dict | None = None) -> dict:
    cfg = dict(DEFAULT_BACKUP_CONFIG)
    if isinstance(existing, dict):
        cfg.update(existing)
    if isinstance(raw, dict):
        for k in (
            "enabled",
            "target",
            "schedule_frequency",
            "schedule_time",
            "schedule_weekday",
            "interval_hours",
            "include_uploads",
            "retention_count",
            "qiniu_backup_bucket",
            "qiniu_prefix",
        ):
            if k in raw:
                cfg[k] = raw[k]

    cfg["enabled"] = bool(cfg.get("enabled", False))
    target = str(cfg.get("target") or "local").strip().lower()
    cfg["target"] = target if target in ("local", "qiniu", "both") else "local"

    freq = str(cfg.get("schedule_frequency") or "daily").strip().lower()
    cfg["schedule_frequency"] = freq if freq in ("daily", "weekly", "interval_hours") else "daily"

    st = str(cfg.get("schedule_time") or "03:00").strip()
    cfg["schedule_time"] = st if _TIME_HHMM_RE.match(st) else "03:00"

    try:
        wd = int(cfg.get("schedule_weekday", 0))
    except (TypeError, ValueError):
        wd = 0
    cfg["schedule_weekday"] = max(0, min(6, wd))

    try:
        ih = int(cfg.get("interval_hours", 24))
    except (TypeError, ValueError):
        ih = 24
    cfg["interval_hours"] = max(1, min(168, ih))

    cfg["include_uploads"] = bool(cfg.get("include_uploads", True))

    try:
        rc = int(cfg.get("retention_count", 7))
    except (TypeError, ValueError):
        rc = 7
    cfg["retention_count"] = max(1, min(100, rc))

    cfg["qiniu_backup_bucket"] = str(cfg.get("qiniu_backup_bucket") or "").strip()[:100]
    raw_prefix = normalize_key_prefix(str(cfg.get("qiniu_prefix") or "backups/sujian")).rstrip("/")
    cfg["qiniu_prefix"] = raw_prefix or "backups/sujian"

    if not isinstance(cfg.get("history"), list):
        cfg["history"] = []
    return cfg


async def get_backup_config(db: AsyncSession) -> dict:
    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "backup"))).scalar_one_or_none()
    stored = dict(row.value or {}) if row and isinstance(row.value, dict) else {}
    return sanitize_backup_config(None, existing=stored)


async def _save_backup_config(db: AsyncSession, cfg: dict, updated_by: int | None = None) -> None:
    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "backup"))).scalar_one_or_none()
    if row:
        row.value = dict(cfg)
        if updated_by is not None:
            row.updated_by = updated_by
    else:
        db.add(SiteSetting(key="backup", value=dict(cfg), updated_by=updated_by))


def _resolve_sqlite_path() -> Path | None:
    url = settings.DATABASE_URL
    if not url.startswith("sqlite"):
        return None
    raw = url.split(":///", 1)[-1] if ":///" in url else ""
    if not raw or raw == ":memory:":
        return None
    return Path(raw)


def _backup_sqlite_sync(src_path: Path, dst_path: Path) -> None:
    src_conn = sqlite3.connect(str(src_path), timeout=30.0)
    dst_conn = sqlite3.connect(str(dst_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


def _try_pg_dump_sync(dst_sql: Path) -> tuple[bool, str | None]:
    pg_dump_bin = shutil.which("pg_dump")
    if not pg_dump_bin:
        return False, "pg_dump not installed"

    # Parse SQLAlchemy asyncpg URL: postgresql+asyncpg://user:pass@host:port/dbname
    url = settings.DATABASE_URL
    normalized = url.replace("postgresql+asyncpg://", "postgresql://", 1).replace("postgresql+psycopg://", "postgresql://", 1)
    parsed = urlparse(normalized)
    host = parsed.hostname or "localhost"
    port = str(parsed.port or 5432)
    user = unquote(parsed.username or "")
    password = unquote(parsed.password or "")
    dbname = (parsed.path or "").lstrip("/")

    env = os.environ.copy()
    if password:
        env["PGPASSWORD"] = password

    cmd = [
        pg_dump_bin,
        "-h",
        host,
        "-p",
        port,
        "-U",
        user,
        "-d",
        dbname,
        "--no-owner",
        "--no-acl",
        "--clean",
        "--if-exists",
        "-f",
        str(dst_sql),
    ]
    try:
        res = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180, check=False)
        if res.returncode == 0 and dst_sql.exists() and dst_sql.stat().st_size > 0:
            return True, None
        return False, (res.stderr or "pg_dump failed")[:200]
    except Exception as exc:
        return False, f"pg_dump error: {exc}"


async def _export_logical_json(db: AsyncSession, dst_json: Path) -> dict[str, int]:
    """Cross-database logical JSON export fallback covering every registered ORM table."""
    table_counts: dict[str, int] = {}
    dump_payload: dict[str, list[dict]] = {}
    for table in Base.metadata.sorted_tables:
        res = await db.execute(select(table))
        rows = [dict(r._mapping) for r in res.all()]
        table_counts[table.name] = len(rows)
        dump_payload[table.name] = rows

    def _default_ser(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return str(obj)

    text_out = json.dumps(dump_payload, ensure_ascii=False, default=_default_ser, indent=2)
    await asyncio.to_thread(dst_json.write_text, text_out, "utf-8")
    return table_counts


async def _collect_table_counts(db: AsyncSession) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        try:
            c = (await db.execute(text(f'SELECT COUNT(*) FROM "{table.name}"'))).scalar_one()
            counts[table.name] = int(c or 0)
        except Exception:
            counts[table.name] = 0
    return counts


def _pack_tar_gz_sync(staging_dir: Path, archive_path: Path, include_uploads: bool) -> int:
    uploads_count = 0
    with tarfile.open(archive_path, "w:gz", compresslevel=6) as tar:
        for item in staging_dir.iterdir():
            tar.add(item, arcname=item.name)
        if include_uploads and settings.upload_path.exists():
            for f in settings.upload_path.rglob("*"):
                if f.is_file():
                    rel = f.relative_to(settings.upload_path).as_posix()
                    tar.add(f, arcname=f"uploads/{rel}")
                    uploads_count += 1
    return uploads_count


def _build_qiniu_backup_cfg(storage_cfg: dict, backup_cfg: dict) -> tuple[dict, str, bool]:
    """Return (effective_qiniu_cfg, target_bucket, ready)."""
    eff = dict(storage_cfg)
    dedicated_bucket = str(backup_cfg.get("qiniu_backup_bucket") or "").strip()
    target_bucket = dedicated_bucket or str(storage_cfg.get("qiniu_bucket") or "").strip()
    eff["qiniu_bucket"] = target_bucket
    ready = bool(
        str(eff.get("qiniu_access_key") or "").strip()
        and str(eff.get("qiniu_secret_key") or "").strip()
        and target_bucket
        and resolve_upload_host(eff)
    )
    return eff, target_bucket, ready


async def run_website_backup(
    db: AsyncSession,
    *,
    trigger: str = "manual",
    actor_id: int | None = None,
) -> dict:
    """Create a complete backup archive (.tar.gz), persist to local and/or Qiniu Cloud, and prune old copies."""
    async with _BACKUP_RUN_LOCK:
        cfg = await get_backup_config(db)
        storage_cfg = await get_storage_config(db)
        target = cfg["target"]
        include_uploads = bool(cfg["include_uploads"])
        retention_count = int(cfg["retention_count"])

        qiniu_eff, qiniu_bucket, qiniu_ready = _build_qiniu_backup_cfg(storage_cfg, cfg)
        if target == "qiniu" and not qiniu_ready:
            raise HTTPException(
                status_code=400,
                detail="已选择「仅备份到七牛云」，但尚未在「存储与图床」填写完整的七牛云 AK / SK / Bucket",
            )

        now_utc = datetime.now(timezone.utc)
        now_cn = now_utc.astimezone(_CN_TZ)
        rand_suffix = secrets.token_hex(6)
        filename = f"sujian_backup_{now_cn.strftime('%Y%m%d_%H%M%S')}_{rand_suffix}.tar.gz"

        db_engine = "postgresql" if settings.DATABASE_URL.startswith("postgresql") else "sqlite"
        db_dump_format = "json-logical"
        table_counts: dict[str, int] = {}

        tmp_root = Path(tempfile.mkdtemp(prefix="sujian_bak_"))
        try:
            staging_dir = tmp_root / "staging"
            db_dir = staging_dir / "database"
            db_dir.mkdir(parents=True, exist_ok=True)

            if db_engine == "sqlite":
                sqlite_src = _resolve_sqlite_path()
                if sqlite_src and sqlite_src.exists():
                    await asyncio.to_thread(_backup_sqlite_sync, sqlite_src, db_dir / "novel.db")
                    db_dump_format = "sqlite-binary"
                    table_counts = await _collect_table_counts(db)
                else:
                    table_counts = await _export_logical_json(db, db_dir / "logical_dump.json")
                    db_dump_format = "json-logical"
            else:
                pg_ok, pg_err = await asyncio.to_thread(_try_pg_dump_sync, db_dir / "postgres.sql")
                if pg_ok:
                    db_dump_format = "pg-sql"
                    table_counts = await _collect_table_counts(db)
                else:
                    logger.warning("pg_dump unavailable (%s); falling back to logical JSON dump", pg_err)
                    table_counts = await _export_logical_json(db, db_dir / "logical_dump.json")
                    db_dump_format = "json-logical"

            manifest = {
                "app": "sujian-novel",
                "filename": filename,
                "created_at": now_utc.isoformat(),
                "trigger": trigger,
                "db_engine": db_engine,
                "db_dump_format": db_dump_format,
                "include_uploads": include_uploads,
                "table_counts": table_counts,
            }
            (staging_dir / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            temp_archive = tmp_root / filename
            uploads_count = await asyncio.to_thread(_pack_tar_gz_sync, staging_dir, temp_archive, include_uploads)
            size_bytes = temp_archive.stat().st_size

            local_saved = False
            qiniu_key = ""
            qiniu_uploaded = False
            warnings: list[str] = []

            if target in ("local", "both"):
                settings.backup_path.mkdir(parents=True, exist_ok=True)
                dest_local = settings.backup_path / filename
                await asyncio.to_thread(shutil.copy2, temp_archive, dest_local)
                local_saved = True

            if target in ("qiniu", "both"):
                if not qiniu_ready:
                    warnings.append("七牛云未配置完整，本次仅保留本地备份")
                else:
                    prefix = normalize_key_prefix(cfg.get("qiniu_prefix") or "backups/sujian")
                    key = f"{prefix}{filename}"
                    raw_bytes = await asyncio.to_thread(temp_archive.read_bytes)
                    ok, err_msg, _lat = await upload_bytes_to_qiniu(
                        qiniu_eff,
                        key=key,
                        data=raw_bytes,
                        filename=filename,
                        content_type="application/gzip",
                        timeout_sec=120.0,
                    )
                    if ok:
                        qiniu_uploaded = True
                        qiniu_key = key
                    else:
                        if target == "qiniu":
                            # Emergency local fallback so backup data isn't silently lost
                            settings.backup_path.mkdir(parents=True, exist_ok=True)
                            await asyncio.to_thread(shutil.copy2, temp_archive, settings.backup_path / filename)
                            local_saved = True
                            warnings.append(f"七牛云上传失败（{err_msg}），已自动兜底保存至本机")
                        else:
                            warnings.append(f"七牛云同步失败：{err_msg}")
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)

        status_str = "partial" if warnings else "success"
        record = {
            "filename": filename,
            "created_at": now_utc.isoformat(),
            "trigger": trigger,
            "size_bytes": size_bytes,
            "db_engine": db_engine,
            "db_dump_format": db_dump_format,
            "include_uploads": include_uploads,
            "uploads_count": uploads_count,
            "local_saved": local_saved,
            "qiniu_uploaded": qiniu_uploaded,
            "qiniu_bucket": qiniu_bucket if qiniu_uploaded else "",
            "qiniu_key": qiniu_key,
            "status": status_str,
            "note": "；".join(warnings) if warnings else "备份完成",
        }

        history = [r for r in cfg.get("history", []) if isinstance(r, dict) and r.get("filename") != filename]
        history.insert(0, record)

        # Enforce retention_count: prune overflow local files & Qiniu objects
        pruned_count = 0
        if len(history) > retention_count:
            to_prune = history[retention_count:]
            history = history[:retention_count]
            for old in to_prune:
                old_fn = str(old.get("filename") or "")
                if old_fn and is_valid_backup_filename(old_fn):
                    old_path = settings.backup_path / old_fn
                    if old_path.exists():
                        try:
                            old_path.unlink()
                        except OSError:
                            pass
                old_qkey = str(old.get("qiniu_key") or "")
                old_qbucket = str(old.get("qiniu_bucket") or qiniu_bucket or "")
                if old_qkey and old_qbucket:
                    await delete_qiniu_object(storage_cfg, key=old_qkey, bucket=old_qbucket)
                pruned_count += 1

        # Also clean orphan local backup files beyond retention_count
        if settings.backup_path.exists():
            disk_files = sorted(
                [p for p in settings.backup_path.iterdir() if p.is_file() and is_valid_backup_filename(p.name)],
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            for extra in disk_files[retention_count:]:
                try:
                    extra.unlink()
                except OSError:
                    pass

        cfg["history"] = history
        cfg["last_run_at"] = now_utc.isoformat()
        cfg["last_status"] = status_str
        cfg["last_filename"] = filename
        cfg["last_message"] = record["note"] + (f"（已自动清理 {pruned_count} 份过期备份）" if pruned_count else "")
        await _save_backup_config(db, cfg, updated_by=actor_id)
        await db.commit()
        return record


async def delete_backup_record(db: AsyncSession, filename: str, actor_id: int | None = None) -> dict:
    if not is_valid_backup_filename(filename):
        raise HTTPException(status_code=400, detail="非法的备份文件名")

    cfg = await get_backup_config(db)
    storage_cfg = await get_storage_config(db)

    target_rec = None
    remaining = []
    for r in cfg.get("history", []):
        if isinstance(r, dict) and r.get("filename") == filename:
            target_rec = r
        else:
            remaining.append(r)

    local_deleted = False
    local_file = settings.backup_path / filename
    if local_file.exists():
        try:
            local_file.unlink()
            local_deleted = True
        except OSError:
            pass

    qiniu_deleted = False
    qiniu_err = None
    if target_rec and target_rec.get("qiniu_key"):
        ok, err = await delete_qiniu_object(
            storage_cfg,
            key=str(target_rec["qiniu_key"]),
            bucket=str(target_rec.get("qiniu_bucket") or cfg.get("qiniu_backup_bucket") or ""),
        )
        qiniu_deleted = ok
        qiniu_err = err

    if not target_rec and not local_deleted:
        raise HTTPException(status_code=404, detail="未找到该备份记录")

    cfg["history"] = remaining
    await _save_backup_config(db, cfg, updated_by=actor_id)
    await db.commit()
    return {
        "filename": filename,
        "local_deleted": local_deleted,
        "qiniu_deleted": qiniu_deleted,
        "qiniu_error": qiniu_err,
    }


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _is_scheduled_backup_due(cfg: dict, now_utc: datetime) -> bool:
    if not cfg.get("enabled"):
        return False

    last_dt = _parse_iso_utc(cfg.get("last_run_at"))
    freq = cfg.get("schedule_frequency", "daily")

    if freq == "interval_hours":
        hours = max(1, int(cfg.get("interval_hours") or 24))
        if last_dt is None:
            return True
        return (now_utc - last_dt) >= timedelta(hours=hours)

    # daily or weekly using Beijing time (UTC+8)
    now_cn = now_utc.astimezone(_CN_TZ)
    hh, mm = [int(x) for x in str(cfg.get("schedule_time") or "03:00").split(":")]
    today_slot_cn = now_cn.replace(hour=hh, minute=mm, second=0, microsecond=0)

    if freq == "daily":
        if now_cn < today_slot_cn:
            return False
        if last_dt is None:
            return True
        return last_dt.astimezone(_CN_TZ) < today_slot_cn

    if freq == "weekly":
        target_wd = int(cfg.get("schedule_weekday", 0))
        if now_cn.weekday() != target_wd or now_cn < today_slot_cn:
            return False
        if last_dt is None:
            return True
        return last_dt.astimezone(_CN_TZ) < today_slot_cn

    return False


def _try_acquire_scheduler_lock() -> Path | None:
    """Multi-worker file lock so only one uvicorn worker executes a due scheduled backup."""
    lock_path = settings.backup_path / ".scheduler.lock"
    settings.backup_path.mkdir(parents=True, exist_ok=True)
    # Remove stale lock older than 10 minutes
    if lock_path.exists():
        try:
            if time.time() - lock_path.stat().st_mtime > 600:
                lock_path.unlink(missing_ok=True)
        except OSError:
            pass
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        return lock_path
    except FileExistsError:
        return None
    except OSError:
        return None


async def backup_scheduler_loop() -> None:
    """Background asyncio scheduler polling every 60s for due automatic website backups."""
    await asyncio.sleep(15)
    while True:
        try:
            async with AsyncSessionLocal() as db:
                cfg = await get_backup_config(db)
                if _is_scheduled_backup_due(cfg, datetime.now(timezone.utc)):
                    lock_path = _try_acquire_scheduler_lock()
                    if lock_path is not None:
                        try:
                            # Re-check under lock in case another worker just completed
                            cfg_fresh = await get_backup_config(db)
                            if _is_scheduled_backup_due(cfg_fresh, datetime.now(timezone.utc)):
                                logger.info("Starting scheduled website backup...")
                                rec = await run_website_backup(db, trigger="scheduled")
                                logger.info(
                                    "Scheduled backup finished: %s (%s bytes, status=%s)",
                                    rec["filename"],
                                    rec["size_bytes"],
                                    rec["status"],
                                )
                        finally:
                            try:
                                lock_path.unlink(missing_ok=True)
                            except OSError:
                                pass
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("Backup scheduler loop error: %s", exc)
        await asyncio.sleep(60)
