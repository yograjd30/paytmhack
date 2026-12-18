"""ARQ background worker settings and Phase 0 heartbeat task."""

from typing import Any

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


async def heartbeat(_ctx: dict[str, Any]) -> str:
    """Periodic worker health check task."""
    logger.info("worker_heartbeat", status="ok")
    return "ok"


async def startup(ctx: dict[str, Any]) -> None:
    """Initialize logging on worker startup."""
    configure_logging(get_settings().log_level)
    ctx["service"] = "flex-line-worker"


class WorkerSettings:
    """ARQ worker configuration."""

    functions = [heartbeat]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
