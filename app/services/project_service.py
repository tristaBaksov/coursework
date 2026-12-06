from asyncpg import Connection

from app.core.deps import CurrentUser
from app.core.errors import AppError, NotFound
from app.repositories import projects_repo
from app.services import access, audit_service
from app.services.common import row_dict, rows_list


async def list_projects(conn: Connection, user: CurrentUser) -> list[dict]:
    return rows_list(await projects_repo.list_projects(conn, user.id, user.is_admin))


async def get_project(conn: Connection, user: CurrentUser, project_id: int) -> dict:
    await access.ensure_project_read(conn, user, project_id)
    project = row_dict(await projects_repo.get_project(conn, project_id))
    if project is None:
        raise NotFound("Проект не найден")
    project["members"] = rows_list(await projects_repo.list_members(conn, project_id))
    return project


async def create_project(conn: Connection, user: CurrentUser, data: dict, ip: str | None) -> dict:
    async with conn.transaction():
        project_id = await projects_repo.insert_project(conn, data["name"], data.get("description"))
        await audit_service.log(conn, user.id, "create", "project", project_id, {"name": data["name"]}, ip)
    return await get_project(conn, user, project_id)


async def update_project(conn: Connection, user: CurrentUser, project_id: int, data: dict, ip: str | None) -> dict:
    async with conn.transaction():
        if not await projects_repo.update_project(conn, project_id, data["name"], data.get("description")):
            raise NotFound("Проект не найден")
        await audit_service.log(conn, user.id, "update", "project", project_id, data, ip)
    return await get_project(conn, user, project_id)


async def delete_project(conn: Connection, user: CurrentUser, project_id: int, ip: str | None) -> None:
    async with conn.transaction():
        if not await projects_repo.delete_project(conn, project_id):
            raise NotFound("Проект не найден")
        await audit_service.log(conn, user.id, "delete", "project", project_id, None, ip)


async def set_members(conn: Connection, user: CurrentUser, project_id: int, user_ids: list[int],
                      ip: str | None) -> dict:
    if await projects_repo.get_project(conn, project_id) is None:
        raise NotFound("Проект не найден")
    if len(set(user_ids)) != len(user_ids):
        raise AppError("Пользователи в списке повторяются")
    async with conn.transaction():
        await projects_repo.replace_members(conn, project_id, user_ids)
        await audit_service.log(conn, user.id, "set_members", "project", project_id, {"user_ids": user_ids}, ip)
    return await get_project(conn, user, project_id)


async def list_environments(conn: Connection) -> list[dict]:
    return rows_list(await projects_repo.list_environments(conn))
