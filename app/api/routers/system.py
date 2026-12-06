import time

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.pool import get_pool
from app.scheduler import jobs

router = APIRouter(tags=["Система"])
STARTED = time.time()


@router.get("/health")
@router.get("/api/health", include_in_schema=False)
async def health():
    """Состояние приложения и БД для оркестратора и мониторинга."""
    db_ok, migrations = False, None
    try:
        async with get_pool().acquire() as conn:
            migrations = await conn.fetchval("SELECT max(version) FROM schema_migrations")
            db_ok = True
    except Exception:
        db_ok = False
    body = {
        "status": "ok" if db_ok else "degraded",
        "app": get_settings().app_name,
        "database": "ok" if db_ok else "unavailable",
        "schema_version": migrations,
        "scheduler": "running" if jobs.is_running() else "stopped",
        "uptime_seconds": int(time.time() - STARTED),
    }
    return JSONResponse(body, status_code=200 if db_ok else 503)
