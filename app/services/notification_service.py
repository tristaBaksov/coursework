import asyncio
import logging

from asyncpg import Connection

from app.repositories import notifications_repo
from app.services import mailer
from app.services.common import rows_list

log = logging.getLogger(__name__)
_background: set[asyncio.Task] = set()

SUBJECTS = {
    "incident_opened": "[HostMonitor] Хост недоступен",
    "incident_closed": "[HostMonitor] Хост восстановлен",
    "info": "[HostMonitor] Уведомление",
}


def schedule_email(emails: list[str], kind: str, message: str) -> None:
    """Письма отправляются в фоне после фиксации транзакции и не задерживают проверку."""
    if not emails:
        return
    task = asyncio.create_task(mailer.send(emails, SUBJECTS.get(kind, SUBJECTS["info"]), message))
    _background.add(task)
    task.add_done_callback(_background.discard)


async def notify_incident(conn: Connection, host_id: int, incident_id: int, kind: str, message: str) -> list[str]:
    """Создаёт уведомления в системе; возвращает email-адреса для рассылки после коммита."""
    rows = await notifications_repo.create_for_recipients(conn, host_id, incident_id, kind, message)
    return [r["email"] for r in rows]


async def list_for_user(conn: Connection, user_id: int, only_unread: bool, limit: int) -> dict:
    items = rows_list(await notifications_repo.list_for_user(conn, user_id, only_unread, limit))
    unread = await notifications_repo.unread_count(conn, user_id)
    return {"items": items, "unread": unread}
