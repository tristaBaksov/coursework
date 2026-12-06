from asyncpg import Connection

from app.core.deps import CurrentUser
from app.core.errors import AppError, Conflict, NotFound
from app.repositories import incidents_repo, notifications_repo, users_repo
from app.services import access, audit_service, notification_service
from app.services.common import page, row_dict, rows_list


async def list_incidents(conn: Connection, user: CurrentUser, status: str | None, host_id: int | None,
                         project_id: int | None, limit: int, offset: int) -> dict:
    rows = await incidents_repo.list_incidents(conn, user.id, user.is_admin, status, host_id, project_id,
                                               limit, offset)
    return page(rows)


async def get_incident(conn: Connection, user: CurrentUser, incident_id: int) -> dict:
    incident = row_dict(await incidents_repo.get_incident(conn, incident_id))
    if incident is None:
        raise NotFound("Инцидент не найден")
    await access.ensure_project_read(conn, user, incident["project_id"])
    incident["checks"] = rows_list(await incidents_repo.checks_during(conn, incident_id))
    return incident


async def create_manual(conn: Connection, user: CurrentUser, host_id: int, description: str,
                        ip: str | None) -> dict:
    host = await access.host_for_write(conn, user, host_id)
    message = f"Зарегистрирован инцидент по хосту «{host['name']}»: {description}"
    async with conn.transaction():
        incident_id = await incidents_repo.open_incident(conn, host_id, description, "manual", user.id)
        if incident_id is None:
            raise Conflict("По этому хосту уже есть открытый инцидент")
        emails = await notification_service.notify_incident(conn, host_id, incident_id, "incident_opened", message)
        await audit_service.log(conn, user.id, "create", "incident", incident_id, {"host_id": host_id}, ip)
    notification_service.schedule_email(emails, "incident_opened", message)
    return await get_incident(conn, user, incident_id)


async def close_manual(conn: Connection, user: CurrentUser, incident_id: int, ip: str | None) -> dict:
    incident = await get_incident(conn, user, incident_id)
    await access.ensure_project_write(conn, user, incident["project_id"])
    message = f"Инцидент #{incident_id} по хосту «{incident['host_name']}» закрыт вручную ({user.full_name})."
    async with conn.transaction():
        if await incidents_repo.close_by_id(conn, incident_id) is None:
            raise Conflict("Инцидент уже закрыт")
        emails = await notification_service.notify_incident(conn, incident["host_id"], incident_id,
                                                            "incident_closed", message)
        await audit_service.log(conn, user.id, "close", "incident", incident_id, None, ip)
    notification_service.schedule_email(emails, "incident_closed", message)
    return await get_incident(conn, user, incident_id)


async def notify_responsible(conn: Connection, user: CurrentUser, incident_id: int, text: str,
                             target_user_id: int | None, ip: str | None) -> int:
    """Ручное уведомление ответственного лица администратором (вариант использования записки)."""
    incident = await get_incident(conn, user, incident_id)
    host_row = await access.host_for_read(conn, user, incident["host_id"])
    recipient_id = target_user_id or host_row["responsible_user_id"]
    if recipient_id is None:
        raise AppError("У хоста не назначен ответственный; выберите получателя", 422)
    recipient = await users_repo.get_by_id(conn, recipient_id)
    if recipient is None:
        raise NotFound("Получатель не найден")
    message = f"Инцидент #{incident_id} («{incident['host_name']}»): {text} — {user.full_name}"
    async with conn.transaction():
        await notifications_repo.create_for_user(conn, recipient_id, "info", message)
        await audit_service.log(conn, user.id, "notify", "incident", incident_id, {"to": recipient_id}, ip)
    notification_service.schedule_email([recipient["email"]], "info", message)
    return recipient_id
