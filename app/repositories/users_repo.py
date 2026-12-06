"""SQL-запросы для пользователей, ролей и refresh-сессий."""
from datetime import datetime
from uuid import UUID

from asyncpg import Connection, Record

USER_COLUMNS = """u.id, u.login, u.email, u.full_name, u.role_id, r.name AS role, r.title AS role_title,
                  u.is_blocked, u.created_at"""


async def get_by_login(conn: Connection, login: str) -> Record | None:
    return await conn.fetchrow(
        f"""SELECT {USER_COLUMNS}, u.password_hash
              FROM users u JOIN roles r ON r.id = u.role_id
             WHERE lower(u.login) = lower($1) OR u.email = lower($1)""",
        login,
    )


async def get_by_id(conn: Connection, user_id: int) -> Record | None:
    return await conn.fetchrow(
        f"SELECT {USER_COLUMNS}, u.password_hash FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = $1",
        user_id,
    )


async def list_users(conn: Connection) -> list[Record]:
    return await conn.fetch(
        f"""SELECT {USER_COLUMNS},
                   COALESCE(array_agg(up.project_id) FILTER (WHERE up.project_id IS NOT NULL), '{{}}') AS project_ids
              FROM users u JOIN roles r ON r.id = u.role_id
              LEFT JOIN user_projects up ON up.user_id = u.id
             GROUP BY u.id, r.id ORDER BY u.id"""
    )


async def insert_user(conn: Connection, login: str, email: str, password_hash: str,
                      full_name: str, role: str) -> int:
    return await conn.fetchval(
        """INSERT INTO users (login, email, password_hash, full_name, role_id)
           VALUES ($1, lower($2), $3, $4, (SELECT id FROM roles WHERE name = $5))
           RETURNING id""",
        login, email, password_hash, full_name, role,
    )


async def update_user(conn: Connection, user_id: int, email: str | None, full_name: str | None,
                      role: str | None, is_blocked: bool | None) -> bool:
    result = await conn.execute(
        """UPDATE users
              SET email = COALESCE(lower($2), email),
                  full_name = COALESCE($3, full_name),
                  role_id = COALESCE((SELECT id FROM roles WHERE name = $4), role_id),
                  is_blocked = COALESCE($5, is_blocked)
            WHERE id = $1""",
        user_id, email, full_name, role, is_blocked,
    )
    return result.endswith(" 1")


async def set_password(conn: Connection, user_id: int, password_hash: str) -> None:
    await conn.execute("UPDATE users SET password_hash = $2 WHERE id = $1", user_id, password_hash)


async def delete_user(conn: Connection, user_id: int) -> bool:
    result = await conn.execute("DELETE FROM users WHERE id = $1", user_id)
    return result == "DELETE 1"


async def count_admins(conn: Connection, exclude_user_id: int) -> int:
    return await conn.fetchval(
        """SELECT count(*) FROM users u JOIN roles r ON r.id = u.role_id
            WHERE r.name = 'admin' AND NOT u.is_blocked AND u.id <> $1""",
        exclude_user_id,
    )


async def list_roles(conn: Connection) -> list[Record]:
    return await conn.fetch("SELECT id, name, title FROM roles ORDER BY id")


async def user_project_ids(conn: Connection, user_id: int) -> list[int]:
    rows = await conn.fetch("SELECT project_id FROM user_projects WHERE user_id = $1", user_id)
    return [r["project_id"] for r in rows]


async def replace_user_projects(conn: Connection, user_id: int, project_ids: list[int]) -> None:
    """Вызывается внутри транзакции: полная замена набора проектов пользователя."""
    await conn.execute("DELETE FROM user_projects WHERE user_id = $1", user_id)
    await conn.execute(
        """INSERT INTO user_projects (user_id, project_id)
           SELECT $1, unnest($2::int[]) ON CONFLICT DO NOTHING""",
        user_id, project_ids,
    )


async def save_refresh_session(conn: Connection, jti: UUID, user_id: int, expires_at: datetime) -> None:
    await conn.execute(
        "INSERT INTO refresh_sessions (jti, user_id, expires_at) VALUES ($1, $2, $3)",
        jti, user_id, expires_at,
    )


async def revoke_refresh_session(conn: Connection, jti: UUID) -> bool:
    """Отзывает сессию; True, если она была активна (защита от повторного использования refresh)."""
    result = await conn.execute(
        "UPDATE refresh_sessions SET revoked = TRUE WHERE jti = $1 AND NOT revoked AND expires_at > now()",
        jti,
    )
    return result == "UPDATE 1"


async def revoke_all_sessions(conn: Connection, user_id: int) -> None:
    await conn.execute("UPDATE refresh_sessions SET revoked = TRUE WHERE user_id = $1 AND NOT revoked", user_id)
