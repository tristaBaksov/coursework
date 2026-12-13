import time

from asyncpg import Connection
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.deps import ADMIN, DEVOPS, CurrentUser, get_conn, get_current_user, require_roles
from app.db.pool import get_pool
from app.repositories import hosts_repo
from app.scheduler import jobs
from app.services import access, healthcheck_service, probes

router = APIRouter(tags=["Система"])
STARTED = time.time()
editors = require_roles(ADMIN, DEVOPS)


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


@router.get("/demo/probe", include_in_schema=False)
async def demo_probe():
    """Встроенная управляемая цель для демонстрации Health Check и уведомлений без внешних проектов."""
    if probes.demo_probe_is_up():
        return {"status": "ok"}
    return JSONResponse({"status": "down", "detail": "Симуляция сбоя хоста"}, status_code=503)


@router.get("/api/demo/probe")
async def demo_probe_status(_: CurrentUser = Depends(get_current_user)):
    return {"up": probes.demo_probe_is_up()}


@router.post("/api/demo/probe/toggle")
async def demo_probe_toggle(up: bool | None = None, user: CurrentUser = Depends(editors),
                            conn: Connection = Depends(get_conn)):
    state = probes.set_demo_probe_up(not probes.demo_probe_is_up() if up is None else up)
    host_ids = await hosts_repo.demo_probe_host_ids(conn)
    results = []
    if host_ids:
        project_ids = await access.accessible_project_ids(conn, user)
        results = await healthcheck_service.check_now(get_pool(), host_ids, project_ids)
    return {"up": state, "checked": len(results), "results": results}
