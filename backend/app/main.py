import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from urllib.parse import urlparse
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.api.v1.router import api_router
from app.core.config import APP_STARTED_AT, settings
from app.core.security import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
import app.models  # noqa: F401 - register all SQLAlchemy models
from app.services.backup import backup_scheduler_loop
from app.services.seed import seed_initial_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

MAX_REQUEST_BODY_BYTES = 8 * 1024 * 1024  # 8 MB global body ceiling
_STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_SENSITIVE_NOCACHE_PREFIXES = ("/api/v1/auth/", "/api/v1/admin/", "/api/v1/studio/", "/api/v1/editor/")


def _ensure_schema_columns(sync_conn) -> None:
    inspector = inspect(sync_conn)
    tables = set(inspector.get_table_names())
    if "works" in tables:
        cols = {c["name"] for c in inspector.get_columns("works")}
        if "like_count" not in cols:
            sync_conn.execute(text("ALTER TABLE works ADD COLUMN like_count BIGINT NOT NULL DEFAULT 0"))
    if "work_contents" in tables:
        cols = {c["name"] for c in inspector.get_columns("work_contents")}
        if "draft_cover_url" not in cols:
            sync_conn.execute(text("ALTER TABLE work_contents ADD COLUMN draft_cover_url VARCHAR(500)"))
        if "draft_tag_names" not in cols:
            col_type = "JSONB" if sync_conn.dialect.name == "postgresql" else "JSON"
            sync_conn.execute(text(f"ALTER TABLE work_contents ADD COLUMN draft_tag_names {col_type}"))
    if "comments" in tables:
        cols = {c["name"] for c in inspector.get_columns("comments")}
        if "reply_to_user_id" not in cols:
            col_type = "BIGINT" if sync_conn.dialect.name == "postgresql" else "INTEGER"
            sync_conn.execute(text(f"ALTER TABLE comments ADD COLUMN reply_to_user_id {col_type}"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_schema_columns)
    async with AsyncSessionLocal() as db:
        try:
            await seed_initial_data(db)
        except IntegrityError:
            # Safe when multiple uvicorn workers race on initial seed of a fresh DB
            await db.rollback()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    settings.backup_path.mkdir(parents=True, exist_ok=True)
    backup_task = asyncio.create_task(backup_scheduler_loop())
    try:
        yield
    finally:
        backup_task.cancel()
        try:
            await backup_task
        except asyncio.CancelledError:
            pass
        await engine.dispose()


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


def _origin_matches_allowed(origin_value: str, request: Request) -> bool:
    try:
        parsed = urlparse(origin_value)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    normalized = f"{parsed.scheme}://{parsed.netloc}".lower()
    allowed = {o.rstrip("/").lower() for o in settings.cors_origins_list}
    # Always allow same-host origin (supports reverse proxy / custom domain)
    req_host = (request.headers.get("X-Forwarded-Host") or request.headers.get("Host") or "").split(",")[0].strip().lower()
    if req_host:
        allowed.add(f"http://{req_host}")
        allowed.add(f"https://{req_host}")
    return normalized in allowed


@app.middleware("http")
async def security_guard_middleware(request: Request, call_next):
    # 1. Request body size protection (DoS mitigation)
    content_length = request.headers.get("Content-Length")
    if content_length:
        try:
            if int(content_length) > MAX_REQUEST_BODY_BYTES:
                return JSONResponse(status_code=413, content={"detail": "请求体超过大小限制（最大 8MB）"})
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "无效的 Content-Length 请求头"})

    # 2. CSRF Origin/Referer defense-in-depth for cookie-authenticated unsafe requests
    if request.method in _STATE_CHANGING_METHODS and (
        request.cookies.get(ACCESS_COOKIE_NAME) or request.cookies.get(REFRESH_COOKIE_NAME)
    ):
        origin = request.headers.get("Origin") or request.headers.get("Referer")
        if origin and not _origin_matches_allowed(origin, request):
            return JSONResponse(status_code=403, content={"detail": "非法跨站请求来源（CSRF 校验未通过）"})

    response: Response = await call_next(request)

    # 3. Comprehensive Security Response Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    if settings.COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    # 4. Prevent proxy/browser caching of authenticated/private API payloads
    if any(request.url.path.startswith(p) for p in _SENSITIVE_NOCACHE_PREFIXES):
        response.headers["Cache-Control"] = "no-store, private"

    return response


app.mount("/uploads", StaticFiles(directory=str(settings.upload_path)), name="uploads")
app.include_router(api_router)


@app.get("/health")
async def health():
    uptime = max(0, int((datetime.now(timezone.utc) - APP_STARTED_AT).total_seconds()))
    return {"status": "ok", "app": settings.APP_NAME, "uptime_seconds": uptime}
