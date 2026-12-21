from collections import defaultdict, deque
import ipaddress
import time
from fastapi import HTTPException, Request


def is_trusted_proxy_ip(host: str | None) -> bool:
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_private
    except ValueError:
        return host in ("localhost", "testclient")


def get_client_ip(request: Request) -> str:
    """Return client IP safely; only trust X-Forwarded-For when behind loopback/private reverse proxy."""
    direct_host = request.client.host if request.client else ""
    if is_trusted_proxy_ip(direct_host):
        fwd = request.headers.get("X-Forwarded-For")
        if fwd:
            return fwd.split(",")[0].strip()[:45]
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()[:45]
    return (direct_host or "unknown")[:45]


class SlidingWindowLimiter:
    """Lightweight in-memory sliding-window rate limiter with bounded memory."""

    def __init__(self, max_buckets: int = 8000) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._max_buckets = max_buckets
        self._last_prune = time.monotonic()

    def _prune_if_needed(self, now: float) -> None:
        if len(self._buckets) < self._max_buckets and (now - self._last_prune) < 300:
            return
        self._last_prune = now
        stale = [k for k, dq in self._buckets.items() if not dq or (now - dq[-1]) > 3600]
        for k in stale:
            del self._buckets[k]

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Record a hit and return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        self._prune_if_needed(now)
        dq = self._buckets[key]
        cutoff = now - window_seconds
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= limit:
            retry_after = max(1, int(window_seconds - (now - dq[0])))
            return False, retry_after
        dq.append(now)
        return True, 0

    def check_only(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Check whether key is currently over limit without recording a hit."""
        now = time.monotonic()
        dq = self._buckets.get(key)
        if not dq:
            return True, 0
        cutoff = now - window_seconds
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= limit:
            retry_after = max(1, int(window_seconds - (now - dq[0])))
            return False, retry_after
        return True, 0

    def clear(self, key: str) -> None:
        self._buckets.pop(key, None)


limiter = SlidingWindowLimiter()


def enforce_rate_limit(
    key: str,
    *,
    limit: int,
    window_seconds: int,
    detail: str = "请求过于频繁，请稍后再试",
) -> None:
    allowed, retry_after = limiter.hit(key, limit=limit, window_seconds=window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"{detail}（约 {retry_after} 秒后重试）",
            headers={"Retry-After": str(retry_after)},
        )
