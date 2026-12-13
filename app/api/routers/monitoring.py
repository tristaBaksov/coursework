"""История проверок, инциденты, уведомления."""
from datetime import datetime
from typing import Literal

from asyncpg import Connection
from fastapi import APIRouter, Depends, Query, Request

from app.api.routers.hosts import file_response
from app.core.deps import ADMIN, DEVOPS, CurrentUser, client_ip, get_conn, get_current_user, require_roles
from app.repositories import checks_repo, notifications_repo
from app.schemas.common import IncidentCreate, Message, NotifyIn
from app.services import export_service, incident_service, notification_service
from app.services.common import page

router = APIRouter(prefix="/api", tags=["Мониторинг"])
editors = require_roles(ADMIN, DEVOPS)


class CheckFilters:
    def __init__(self, host_id: int | None = None, project_id: int | None = None,
                 status: Literal["UP", "DOWN"] | None = None, date_from: datetime | None = None,
                 date_to: datetime | None = None, limit: int = Query(100, ge=1, le=1000),
                 offset: int = Query(0, ge=0)):
        self.values = {"host_id": host_id, "project_id": project_id, "status": status,
                       "date_from": date_from, "date_to": date_to, "limit": limit, "offset": offset}


@router.get("/checks")
async def check_history(filters: CheckFilters = Depends(), user: CurrentUser = Depends(get_current_user),
                        conn: Connection = Depends(get_conn)):
    return page(await checks_repo.history(conn, user.id, user.is_admin, **filters.values))


@router.get("/checks/export")
async def export_checks(fmt: Literal["csv", "xlsx"] = "csv", filters: CheckFilters = Depends(),
                        user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    values = filters.values | {"limit": 100000, "offset": 0}
    rows = page(await checks_repo.history(conn, user.id, user.is_admin, **values))["items"]
    if fmt == "csv":
        return file_response(export_service.to_csv(rows, export_service.CHECK_COLUMNS), "checks", "csv")
    content = export_service.to_xlsx([("История проверок", rows, export_service.CHECK_COLUMNS)])
    return file_response(content, "checks", "xlsx")


@router.get("/incidents")
async def list_incidents(status: Literal["open", "closed"] | None = None, host_id: int | None = None,
                         project_id: int | None = None, limit: int = Query(50, ge=1, le=500),
                         offset: int = Query(0, ge=0), user: CurrentUser = Depends(get_current_user),
                         conn: Connection = Depends(get_conn)):
    return await incident_service.list_incidents(conn, user, status, host_id, project_id, limit, offset)


@router.get("/incidents/{incident_id}")
async def get_incident(incident_id: int, user: CurrentUser = Depends(get_current_user),
                       conn: Connection = Depends(get_conn)):
    return await incident_service.get_incident(conn, user, incident_id)


@router.post("/incidents", status_code=201)
async def create_incident(body: IncidentCreate, request: Request, user: CurrentUser = Depends(editors),
                          conn: Connection = Depends(get_conn)):
    return await incident_service.create_manual(conn, user, body.host_id, body.description, client_ip(request))


@router.post("/incidents/{incident_id}/close")
async def close_incident(incident_id: int, request: Request, user: CurrentUser = Depends(editors),
                         conn: Connection = Depends(get_conn)):
    return await incident_service.close_manual(conn, user, incident_id, client_ip(request))


@router.post("/incidents/{incident_id}/notify", response_model=Message)
async def notify(incident_id: int, body: NotifyIn, request: Request, user: CurrentUser = Depends(require_roles(ADMIN)),
                 conn: Connection = Depends(get_conn)):
    await incident_service.notify_responsible(conn, user, incident_id, body.message, body.user_id, client_ip(request))
    return {"detail": "Уведомление отправлено"}


@router.get("/notifications")
async def notifications(only_unread: bool = False, limit: int = Query(50, ge=1, le=200),
                        user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await notification_service.list_for_user(conn, user.id, only_unread, limit)


@router.get("/notifications/unread-count")
async def unread_count(user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return {"unread": await notifications_repo.unread_count(conn, user.id)}


@router.post("/notifications/{notification_id}/read", response_model=Message)
async def mark_read(notification_id: int, user: CurrentUser = Depends(get_current_user),
                    conn: Connection = Depends(get_conn)):
    await notifications_repo.mark_read(conn, user.id, notification_id)
    return {"detail": "Отмечено как прочитанное"}


@router.post("/notifications/read-all")
async def mark_all_read(user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return {"updated": await notifications_repo.mark_all_read(conn, user.id)}


@router.post("/notifications/test")
async def test_notification(user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await notification_service.send_test(conn, user.id, user.email, user.full_name)
