from datetime import datetime
from typing import Literal

from asyncpg import Connection
from fastapi import APIRouter, Depends

from app.api.routers.hosts import file_response
from app.core.deps import CurrentUser, get_conn, get_current_user
from app.services import export_service, report_service

router = APIRouter(prefix="/api", tags=["Отчёты"])


@router.get("/dashboard")
async def dashboard(user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await report_service.dashboard(conn, user)


@router.get("/reports/availability")
async def availability(date_from: datetime | None = None, date_to: datetime | None = None,
                       user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await report_service.availability_report(conn, user, date_from, date_to)


@router.get("/reports/availability/export")
async def availability_export(fmt: Literal["xlsx", "csv"] = "xlsx", date_from: datetime | None = None,
                              date_to: datetime | None = None, user: CurrentUser = Depends(get_current_user),
                              conn: Connection = Depends(get_conn)):
    report = await report_service.availability_report(conn, user, date_from, date_to)
    if fmt == "csv":
        content = export_service.to_csv(report["hosts"], export_service.AVAILABILITY_COLUMNS)
        return file_response(content, "availability", "csv")
    return file_response(export_service.report_xlsx(report), "availability", "xlsx")
