from datetime import datetime, timedelta, timezone
import time

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.community import AuditLog, SiteSetting

_LAST_PRUNE_TS: float = 0.0
_PRUNE_INTERVAL_SECONDS = 3600.0  # Check auto-retention at most once per hour per worker


async def get_audit_retention_days(db: AsyncSession) -> int:
    row = (await db.execute(select(SiteSetting).where(SiteSetting.key == "audit"))).scalar_one_or_none()
    if row and isinstance(row.value, dict):
        try:
            days = int(row.value.get("retention_days", 0))
            return max(0, min(3650, days))
        except (TypeError, ValueError):
            return 0
    return 0


async def prune_audit_logs_older_than(db: AsyncSession, days: int) -> int:
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    res = await db.execute(delete(AuditLog).where(AuditLog.created_at < cutoff))
    return int(res.rowcount or 0)


async def maybe_prune_audit_logs(db: AsyncSession) -> None:
    global _LAST_PRUNE_TS
    now_ts = time.monotonic()
    if now_ts - _LAST_PRUNE_TS < _PRUNE_INTERVAL_SECONDS:
        return
    _LAST_PRUNE_TS = now_ts
    retention_days = await get_audit_retention_days(db)
    if retention_days > 0:
        await prune_audit_logs_older_than(db, retention_days)


async def record_audit(
    db: AsyncSession,
    *,
    actor_id: int | None,
    action: str,
    target_type: str,
    target_id: int | None = None,
    detail: dict | None = None,
    ip_address: str | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
            ip_address=ip_address,
        )
    )
    await maybe_prune_audit_logs(db)
