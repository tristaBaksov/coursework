from asyncpg import Connection

from app.core.errors import AppError, NotFound
from app.core.security import hash_password
from app.repositories import users_repo
from app.services import audit_service
from app.services.common import row_dict, rows_list


async def list_users(conn: Connection) -> list[dict]:
    return rows_list(await users_repo.list_users(conn))


async def get_user(conn: Connection, user_id: int) -> dict:
    users = [u for u in await list_users(conn) if u["id"] == user_id]
    if not users:
        raise NotFound("Пользователь не найден")
    return users[0]


async def create_user(conn: Connection, data: dict, actor_id: int, ip: str | None) -> dict:
    async with conn.transaction():
        user_id = await users_repo.insert_user(conn, data["login"], data["email"],
                                               hash_password(data["password"]), data["full_name"], data["role"])
        await users_repo.replace_user_projects(conn, user_id, data.get("project_ids") or [])
        await audit_service.log(conn, actor_id, "create", "user", user_id,
                                {"login": data["login"], "role": data["role"]}, ip)
    return await get_user(conn, user_id)


async def _guard_last_admin(conn: Connection, user_id: int, data: dict) -> None:
    target = await users_repo.get_by_id(conn, user_id)
    if target is None:
        raise NotFound("Пользователь не найден")
    loses_admin = data.get("role") not in (None, "admin") or data.get("is_blocked") is True
    if target["role"] == "admin" and loses_admin and await users_repo.count_admins(conn, user_id) == 0:
        raise AppError("Нельзя лишить прав или заблокировать последнего администратора", 409)


async def update_user(conn: Connection, user_id: int, data: dict, actor_id: int, ip: str | None) -> dict:
    await _guard_last_admin(conn, user_id, data)
    async with conn.transaction():
        await users_repo.update_user(conn, user_id, data.get("email"), data.get("full_name"),
                                     data.get("role"), data.get("is_blocked"))
        if data.get("project_ids") is not None:
            await users_repo.replace_user_projects(conn, user_id, data["project_ids"])
        if data.get("is_blocked"):
            await users_repo.revoke_all_sessions(conn, user_id)
        await audit_service.log(conn, actor_id, "update", "user", user_id,
                                {k: v for k, v in data.items() if v is not None}, ip)
    return await get_user(conn, user_id)


async def reset_password(conn: Connection, user_id: int, new_password: str, actor_id: int, ip: str | None) -> None:
    if await users_repo.get_by_id(conn, user_id) is None:
        raise NotFound("Пользователь не найден")
    async with conn.transaction():
        await users_repo.set_password(conn, user_id, hash_password(new_password))
        await users_repo.revoke_all_sessions(conn, user_id)
        await audit_service.log(conn, actor_id, "reset_password", "user", user_id, None, ip)


async def delete_user(conn: Connection, user_id: int, actor_id: int, ip: str | None) -> None:
    if user_id == actor_id:
        raise AppError("Нельзя удалить собственную учётную запись", 409)
    await _guard_last_admin(conn, user_id, {"is_blocked": True})
    async with conn.transaction():
        target = row_dict(await users_repo.get_by_id(conn, user_id))
        await users_repo.delete_user(conn, user_id)
        await audit_service.log(conn, actor_id, "delete", "user", user_id, {"login": target["login"]}, ip)


async def list_roles(conn: Connection) -> list[dict]:
    return rows_list(await users_repo.list_roles(conn))
