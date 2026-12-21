import logging
import httpx

from app.core.config import settings

logger = logging.getLogger("sujian.cache")


async def revalidate_nuxt_paths(paths: list[str]) -> None:
    """Notify Nuxt Nitro cache invalidation endpoint after publish/edit/unpublish."""
    if not settings.NUXT_REVALIDATE_URL:
        return
    try:
        async with httpx.AsyncClient(timeout=1.5, trust_env=False) as client:
            await client.post(
                settings.NUXT_REVALIDATE_URL,
                json={"paths": paths},
                headers={"X-Revalidate-Secret": settings.REVALIDATE_SECRET},
            )
    except Exception as exc:
        logger.debug("Nuxt cache revalidate skipped: %s", exc)
