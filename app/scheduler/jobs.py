"""Фоновая служба Health Check на APScheduler."""
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import get_settings
from app.db.pool import get_pool
from app.services import healthcheck_service

log = logging.getLogger("hostmonitor.scheduler")
_scheduler: AsyncIOScheduler | None = None


async def healthcheck_tick() -> None:
    try:
        await healthcheck_service.run_due_checks(get_pool())
    except Exception:
        # сбой одной итерации (например, временно недоступна БД) не останавливает планировщик
        log.exception("Итерация Health Check завершилась ошибкой")


async def cleanup_tick() -> None:
    try:
        removed = await healthcheck_service.cleanup_history(get_pool())
        log.info("Удалено старых результатов проверок: %d", removed)
    except Exception:
        log.exception("Очистка истории проверок завершилась ошибкой")


def start() -> None:
    global _scheduler
    settings = get_settings()
    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(healthcheck_tick, "interval", seconds=settings.healthcheck_tick_seconds,
                       id="healthcheck", max_instances=1, coalesce=True)
    _scheduler.add_job(cleanup_tick, "interval", hours=6, id="cleanup", max_instances=1, coalesce=True)
    _scheduler.start()
    log.info("Планировщик Health Check запущен (такт %d с)", settings.healthcheck_tick_seconds)


def shutdown() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def is_running() -> bool:
    return _scheduler is not None and _scheduler.running
