"""Проверки доступа к проектам и хостам на уровне данных."""
from asyncpg import Connection

from app.core.deps import ADMIN, DEVOPS, CurrentUser
from app.core.errors import Forbidden, NotFound
from app.repositories import hosts_repo, projects_repo, users_repo


async def ensure_project_read(conn: Connection, user: CurrentUser, project_id: int) -> None:
    if user.is_admin:
        return
    if not await projects_repo.has_access(conn, user.id, project_id):
        raise Forbidden("Нет доступа к проекту")


async def ensure_project_write(conn: Connection, user: CurrentUser, project_id: int) -> None:
    if user.role == ADMIN:
        return
    if user.role != DEVOPS or not await projects_repo.has_access(conn, user.id, project_id):
        raise Forbidden("Изменять инфраструктуру можно только в назначенных вам проектах")


async def host_for_read(conn: Connection, user: CurrentUser, host_id: int):
    host = await hosts_repo.get_host(conn, host_id)
    if host is None:
        raise NotFound("Хост не найден")
    await ensure_project_read(conn, user, host["project_id"])
    return host


async def host_for_write(conn: Connection, user: CurrentUser, host_id: int):
    host = await hosts_repo.get_host(conn, host_id)
    if host is None:
        raise NotFound("Хост не найден")
    await ensure_project_write(conn, user, host["project_id"])
    return host


async def ensure_hosts_write(conn: Connection, user: CurrentUser, host_ids: list[int]) -> None:
    rows = await hosts_repo.get_project_ids(conn, host_ids)
    if len(rows) != len(set(host_ids)):
        raise NotFound("Часть хостов не найдена")
    for project_id in {r["project_id"] for r in rows}:
        await ensure_project_write(conn, user, project_id)


async def accessible_project_ids(conn: Connection, user: CurrentUser) -> list[int] | None:
    """None означает «все проекты» (администратор)."""
    if user.is_admin:
        return None
    return await users_repo.user_project_ids(conn, user.id)
