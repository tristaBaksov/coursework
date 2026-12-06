from datetime import datetime, timezone
from typing import Literal

from asyncpg import Connection
from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile

from app.core.deps import ADMIN, DEVOPS, CurrentUser, client_ip, get_conn, get_current_user, require_roles
from app.core.errors import AppError
from app.db.pool import get_pool
from app.schemas.common import Message
from app.schemas.hosts import BulkDeleteIn, BulkEnvironmentIn, HealthCheckSettings, HostIn, HostOut, HostPage
from app.services import access, export_service, healthcheck_service, host_service, import_service

router = APIRouter(prefix="/api/hosts", tags=["Хосты"])
editors = require_roles(ADMIN, DEVOPS)
MAX_IMPORT_BYTES = 2 * 1024 * 1024


class HostFilters:
    def __init__(
        self,
        search: str | None = Query(None, max_length=100, description="Имя или начало IP-адреса"),
        project_id: int | None = None,
        environment_id: int | None = None,
        status: Literal["UP", "DOWN", "UNKNOWN"] | None = None,
        sort: str = Query("name", max_length=20),
        direction: Literal["asc", "desc"] = "asc",
        limit: int = Query(50, ge=1, le=1000),
        offset: int = Query(0, ge=0),
    ):
        self.values = {"search": search.strip() if search and search.strip() else None,
                       "project_id": project_id, "environment_id": environment_id, "status": status,
                       "sort": sort, "direction": direction, "limit": limit, "offset": offset}


def file_response(content: bytes, name: str, fmt: str) -> Response:
    media = "text/csv; charset=utf-8" if fmt == "csv" else \
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    return Response(content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{name}_{stamp}.{fmt}"'})


@router.get("", response_model=HostPage)
async def list_hosts(filters: HostFilters = Depends(), user: CurrentUser = Depends(get_current_user),
                     conn: Connection = Depends(get_conn)):
    return await host_service.list_hosts(conn, user, **filters.values)


@router.get("/export")
async def export_hosts(fmt: Literal["csv", "xlsx"] = "csv", filters: HostFilters = Depends(),
                       user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    values = filters.values | {"limit": 100000, "offset": 0}
    rows = (await host_service.list_hosts(conn, user, **values))["items"]
    if fmt == "csv":
        return file_response(export_service.to_csv(rows, export_service.HOST_COLUMNS), "hosts", "csv")
    content = export_service.to_xlsx([("Хосты", rows, export_service.HOST_COLUMNS)])
    return file_response(content, "hosts", "xlsx")


@router.get("/import/template")
async def import_template(_: CurrentUser = Depends(editors)):
    return Response(("﻿" + import_service.TEMPLATE).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="hosts_template.csv"'})


@router.post("/import")
async def import_hosts(request: Request, file: UploadFile = File(...), dry_run: bool = False,
                       user: CurrentUser = Depends(editors), conn: Connection = Depends(get_conn)):
    raw = await file.read(MAX_IMPORT_BYTES + 1)
    if len(raw) > MAX_IMPORT_BYTES:
        raise AppError("Файл больше 2 МБ", 413)
    return await import_service.import_hosts(conn, user, raw, dry_run, client_ip(request))


@router.post("/check-all")
async def check_all(user: CurrentUser = Depends(editors), conn: Connection = Depends(get_conn)):
    project_ids = await access.accessible_project_ids(conn, user)
    results = await healthcheck_service.check_now(get_pool(), None, project_ids)
    return {"checked": len(results), "results": results}


@router.post("/bulk/environment")
async def bulk_environment(body: BulkEnvironmentIn, request: Request, user: CurrentUser = Depends(editors),
                           conn: Connection = Depends(get_conn)):
    count = await host_service.bulk_set_environment(conn, user, body.host_ids, body.environment_id,
                                                    client_ip(request))
    return {"updated": count}


@router.post("/bulk/delete")
async def bulk_delete(body: BulkDeleteIn, request: Request, user: CurrentUser = Depends(editors),
                      conn: Connection = Depends(get_conn)):
    return {"deleted": await host_service.bulk_delete(conn, user, body.host_ids, client_ip(request))}


@router.get("/{host_id}")
async def get_host(host_id: int, user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await host_service.get_host(conn, user, host_id)


@router.post("", response_model=HostOut, status_code=201)
async def create_host(body: HostIn, request: Request, user: CurrentUser = Depends(editors),
                      conn: Connection = Depends(get_conn)):
    return await host_service.create_host(conn, user, body.model_dump(), client_ip(request))


@router.put("/{host_id}", response_model=HostOut)
async def update_host(host_id: int, body: HostIn, request: Request, user: CurrentUser = Depends(editors),
                      conn: Connection = Depends(get_conn)):
    return await host_service.update_host(conn, user, host_id, body.model_dump(), client_ip(request))


@router.put("/{host_id}/health-check", response_model=HostOut)
async def set_health_check(host_id: int, body: HealthCheckSettings, request: Request,
                           user: CurrentUser = Depends(editors), conn: Connection = Depends(get_conn)):
    return await host_service.set_health_settings(conn, user, host_id, body.model_dump(), client_ip(request))


@router.delete("/{host_id}", response_model=Message)
async def delete_host(host_id: int, request: Request, user: CurrentUser = Depends(editors),
                      conn: Connection = Depends(get_conn)):
    await host_service.delete_host(conn, user, host_id, client_ip(request))
    return {"detail": "Хост удалён"}


@router.post("/{host_id}/check")
async def check_host(host_id: int, user: CurrentUser = Depends(editors), conn: Connection = Depends(get_conn)):
    await access.host_for_read(conn, user, host_id)
    results = await healthcheck_service.check_now(get_pool(), [host_id], None)
    return results[0]
