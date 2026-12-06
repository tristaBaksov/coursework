from datetime import datetime, timedelta, timezone

from asyncpg import Connection

from app.core.deps import CurrentUser
from app.core.errors import AppError
from app.repositories import audit_repo, incidents_repo, reports_repo
from app.services import host_service
from app.services.common import row_dict, rows_list


def resolve_period(date_from: datetime | None, date_to: datetime | None) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    date_to = date_to or now
    date_from = date_from or date_to - timedelta(days=7)
    if date_from.tzinfo is None:
        date_from = date_from.replace(tzinfo=timezone.utc)
    if date_to.tzinfo is None:
        date_to = date_to.replace(tzinfo=timezone.utc)
    if date_from >= date_to:
        raise AppError("Начало периода должно быть раньше конца", 422)
    if date_to - date_from > timedelta(days=366):
        raise AppError("Период отчёта не может превышать один год", 422)
    return date_from, date_to


async def availability_report(conn: Connection, user: CurrentUser, date_from: datetime | None,
                              date_to: datetime | None) -> dict:
    start, end = resolve_period(date_from, date_to)
    return {
        "period": {"from": start, "to": end},
        "summary": row_dict(await reports_repo.summary(conn, user.id, user.is_admin, start, end)),
        "hosts": rows_list(await reports_repo.availability(conn, user.id, user.is_admin, start, end)),
        "daily": rows_list(await reports_repo.daily_uptime(conn, user.id, user.is_admin, start, end)),
        "distribution": rows_list(await reports_repo.distribution(conn, user.id, user.is_admin)),
    }


async def dashboard(conn: Connection, user: CurrentUser) -> dict:
    return {
        "hosts": await host_service.counters(conn, user),
        "open_incidents": await incidents_repo.open_count(conn, user.id, user.is_admin),
        "events": rows_list(await audit_repo.recent_events(conn, user.id, user.is_admin, 10)),
        "distribution": rows_list(await reports_repo.distribution(conn, user.id, user.is_admin)),
    }
