from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_STARTED_AT = datetime.now(timezone.utc)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "素笺文学"
    ENV: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/novel.db"

    JWT_SECRET_KEY: str = "dev-local-jwt-secret-key-please-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    COOKIE_SECURE: bool = False
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    NUXT_REVALIDATE_URL: str = "http://127.0.0.1:3000/api/_internal/revalidate"
    REVALIDATE_SECRET: str = "dev-revalidate-secret"

    UPLOAD_DIR: str = "./uploads"
    BACKUP_DIR: str = "./backups"
    MAX_COVER_SIZE_MB: int = 5

    EMAIL_DEV_MODE: bool = True
    SMTP_HOST: str = ""
    SMTP_PORT: int = 465
    SMTP_USE_TLS: bool = True
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    DEFAULT_ADMIN_EMAIL: str = "admin@sujian.com"
    DEFAULT_ADMIN_PASSWORD: str = "Admin123456!"
    DEFAULT_ADMIN_NICKNAME: str = "站长"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def backup_path(self) -> Path:
        p = Path(self.BACKUP_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
