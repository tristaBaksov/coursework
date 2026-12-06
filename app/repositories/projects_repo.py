"""SQL-запросы для проектов, участников проектов и окружений."""
from asyncpg import Connection, Record


async def list_projects(conn: Connection, user_id: int, is_admin: bool) -> list[Record]:
    return await conn.fetch(
        """SELECT p.id, p.name, p.description, p.created_at,
                  count(h.id) AS hosts_total,
                  count(h.id) FILTER (WHERE h.status = 'DOWN') AS hosts_down,
                  (SELECT count(*) FROM user_projects up WHERE up.project_id = p.id) AS members_total
             FROM projects p LEFT JOIN hosts h ON h.project_id = p.id
            WHERE $2 OR p.id IN (SELECT project_id FROM user_projects WHERE user_id = $1)
            GROUP BY p.id ORDER BY p.name""",
        user_id, is_admin,
    )


async def get_project(conn: Connection, project_id: int) -> Record | None:
    return await conn.fetchrow("SELECT id, name, description, created_at FROM projects WHERE id = $1", project_id)


async def insert_project(conn: Connection, name: str, description: str | None) -> int:
    return await conn.fetchval(
        "INSERT INTO projects (name, description) VALUES ($1, $2) RETURNING id", name, description
    )


async def update_project(conn: Connection, project_id: int, name: str, description: str | None) -> bool:
    result = await conn.execute(
        "UPDATE projects SET name = $2, description = $3 WHERE id = $1", project_id, name, description
    )
    return result == "UPDATE 1"


async def delete_project(conn: Connection, project_id: int) -> bool:
    result = await conn.execute("DELETE FROM projects WHERE id = $1", project_id)
    return result == "DELETE 1"


async def list_members(conn: Connection, project_id: int) -> list[Record]:
    return await conn.fetch(
        """SELECT u.id, u.login, u.full_name, r.name AS role, up.granted_at
             FROM user_projects up
             JOIN users u ON u.id = up.user_id JOIN roles r ON r.id = u.role_id
            WHERE up.project_id = $1 ORDER BY u.full_name""",
        project_id,
    )


async def replace_members(conn: Connection, project_id: int, user_ids: list[int]) -> None:
    """Вызывается внутри транзакции: полная замена состава участников проекта."""
    await conn.execute(
        "DELETE FROM user_projects WHERE project_id = $1 AND NOT (user_id = ANY($2::int[]))",
        project_id, user_ids,
    )
    await conn.execute(
        """INSERT INTO user_projects (user_id, project_id)
           SELECT unnest($2::int[]), $1 ON CONFLICT DO NOTHING""",
        project_id, user_ids,
    )


async def has_access(conn: Connection, user_id: int, project_id: int) -> bool:
    return await conn.fetchval(
        "SELECT EXISTS (SELECT 1 FROM user_projects WHERE user_id = $1 AND project_id = $2)",
        user_id, project_id,
    )


async def list_environments(conn: Connection) -> list[Record]:
    return await conn.fetch(
        """SELECT e.id, e.name, e.title, count(h.id) AS hosts_total
             FROM environments e LEFT JOIN hosts h ON h.environment_id = e.id
            GROUP BY e.id ORDER BY e.id"""
    )


async def find_project_id_by_name(conn: Connection, name: str) -> int | None:
    return await conn.fetchval("SELECT id FROM projects WHERE lower(name) = lower($1)", name)


async def find_environment_id_by_name(conn: Connection, name: str) -> int | None:
    return await conn.fetchval(
        "SELECT id FROM environments WHERE lower(name) = lower($1) OR lower(title) = lower($1)", name
    )
