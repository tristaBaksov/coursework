from asyncpg import Connection

from app.core.config import get_settings
from app.core.deps import CurrentUser
from app.core.errors import AppError, NotFound
from app.repositories import checks_repo, hosts_repo, incidents_repo, projects_repo, users_repo
from app.services import access, audit_service
from app.services.common import page, row_dict, rows_list


def default_health_settings() -> dict:
    s = get_settings()
    return {"method": "icmp", "interval_seconds": s.healthcheck_default_interval,
            "timeout_seconds": s.healthcheck_default_timeout, "port": None, "http_url": None, "enabled": True}


async def list_hosts(conn: Connection, user: CurrentUser, **filters) -> dict:
    rows = await hosts_repo.list_hosts(conn, user.id, user.is_admin, **filters)
    return page(rows)


async def get_host(conn: Connection, user: CurrentUser, host_id: int) -> dict:
    host = row_dict(await access.host_for_read(conn, user, host_id))
    host["recent_checks"] = rows_list(await checks_repo.recent_for_host(conn, host_id, 100))
    host["transitions"] = rows_list(await checks_repo.status_transitions(conn, host_id, 30))
    incidents = await incidents_repo.list_incidents(conn, user.id, True, None, host_id, None, 20, 0)
    host["incidents"] = page(incidents)["items"]
    return host


async def _validate_refs(conn: Connection, data: dict) -> None:
    envs = {e["id"] for e in await projects_repo.list_environments(conn)}
    if data["environment_id"] not in envs:
        raise AppError("Окружение не найдено", 422)
    if await projects_repo.get_project(conn, data["project_id"]) is None:
        raise AppError("Проект не найден", 422)
    responsible = data.get("responsible_user_id")
    if responsible is None:
        return
    user = await users_repo.get_by_id(conn, responsible)
    if user is None or user["is_blocked"]:
        raise AppError("Ответственный пользователь не найден или заблокирован", 422)
    if user["role"] != "admin" and not await projects_repo.has_access(conn, responsible, data["project_id"]):
        raise AppError("Ответственный должен иметь доступ к проекту хоста", 422)


async def create_host(conn: Connection, user: CurrentUser, data: dict, ip: str | None) -> dict:
    await access.ensure_project_write(conn, user, data["project_id"])
    await _validate_refs(conn, data)
    health = data.pop("health_check", None) or default_health_settings()
    async with conn.transaction():
        host_id = await hosts_repo.insert_host(conn, data)
        await hosts_repo.upsert_health_settings(conn, host_id, health)
        await audit_service.log(conn, user.id, "create", "host", host_id,
                                {"name": data["name"], "ip": data["ip_address"]}, ip)
    return row_dict(await hosts_repo.get_host(conn, host_id))


async def update_host(conn: Connection, user: CurrentUser, host_id: int, data: dict, ip: str | None) -> dict:
    current = await access.host_for_write(conn, user, host_id)
    if data["project_id"] != current["project_id"]:
        await access.ensure_project_write(conn, user, data["project_id"])
    await _validate_refs(conn, data)
    health = data.pop("health_check", None)
    async with conn.transaction():
        await hosts_repo.update_host(conn, host_id, data)
        if health is not None:
            await hosts_repo.upsert_health_settings(conn, host_id, health)
        await audit_service.log(conn, user.id, "update", "host", host_id, {"name": data["name"]}, ip)
    return row_dict(await hosts_repo.get_host(conn, host_id))


async def set_health_settings(conn: Connection, user: CurrentUser, host_id: int, data: dict, ip: str | None) -> dict:
    await access.host_for_write(conn, user, host_id)
    async with conn.transaction():
        await hosts_repo.upsert_health_settings(conn, host_id, data)
        await audit_service.log(conn, user.id, "health_settings", "host", host_id, data, ip)
    return row_dict(await hosts_repo.get_host(conn, host_id))


async def delete_host(conn: Connection, user: CurrentUser, host_id: int, ip: str | None) -> None:
    host = await access.host_for_write(conn, user, host_id)
    async with conn.transaction():
        if not await hosts_repo.delete_host(conn, host_id):
            raise NotFound("Хост не найден")
        await audit_service.log(conn, user.id, "delete", "host", host_id, {"name": host["name"]}, ip)


async def bulk_set_environment(conn: Connection, user: CurrentUser, host_ids: list[int], env_id: int,
                               ip: str | None) -> int:
    await access.ensure_hosts_write(conn, user, host_ids)
    if env_id not in {e["id"] for e in await projects_repo.list_environments(conn)}:
        raise AppError("Окружение не найдено", 422)
    async with conn.transaction():
        count = await hosts_repo.bulk_set_environment(conn, host_ids, env_id)
        await audit_service.log(conn, user.id, "bulk_environment", "host", None,
                                {"host_ids": host_ids, "environment_id": env_id}, ip)
    return count


async def bulk_delete(conn: Connection, user: CurrentUser, host_ids: list[int], ip: str | None) -> int:
    await access.ensure_hosts_write(conn, user, host_ids)
    async with conn.transaction():
        count = await hosts_repo.bulk_delete(conn, host_ids)
        await audit_service.log(conn, user.id, "bulk_delete", "host", None, {"host_ids": host_ids}, ip)
    return count


async def counters(conn: Connection, user: CurrentUser) -> dict:
    return row_dict(await hosts_repo.status_counters(conn, user.id, user.is_admin))
