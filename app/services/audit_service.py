from asyncpg import Connection

from app.repositories import audit_repo
from app.services.common import page, safe_ip


async def log(conn: Connection, user_id: int | None, action: str, entity: str,
              entity_id: int | None = None, details: dict | None = None, ip: str | None = None) -> None:
    await audit_repo.write(conn, user_id, action, entity, entity_id, details, safe_ip(ip))


async def list_entries(conn: Connection, entity: str | None, user_id: int | None, action: str | None,
                       limit: int, offset: int) -> dict:
    return page(await audit_repo.list_entries(conn, entity, user_id, action, limit, offset))
