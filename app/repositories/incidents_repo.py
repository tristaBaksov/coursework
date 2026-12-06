"""SQL-запросы для инцидентов."""
from asyncpg import Connection, Record

LIST_SQL = """
SELECT v.*, count(*) OVER () AS total_count
  FROM v_incident_details v
 WHERE ($2::boolean OR v.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))
   AND ($3::text IS NULL OR v.status = $3)
   AND ($4::int IS NULL OR v.host_id = $4)
   AND ($5::int IS NULL OR v.project_id = $5)
 ORDER BY (v.status = 'open') DESC, v.opened_at DESC
 LIMIT $6 OFFSET $7"""


async def open_incident(conn: Connection, host_id: int, description: str,
                        source: str = "auto", created_by: int | None = None) -> int | None:
    """Открывает инцидент; None, если открытый уже есть (дубль отсекает частичный уникальный индекс)."""
    return await conn.fetchval(
        """INSERT INTO incidents (host_id, description, source, created_by)
           VALUES ($1, $2, $3, $4)
           ON CONFLICT (host_id) WHERE status = 'open' DO NOTHING
           RETURNING id""",
        host_id, description, source, created_by,
    )


async def close_open_incident(conn: Connection, host_id: int) -> int | None:
    """Закрывает открытый инцидент хоста; closed_at проставляет триггер."""
    return await conn.fetchval(
        "UPDATE incidents SET status = 'closed' WHERE host_id = $1 AND status = 'open' RETURNING id",
        host_id,
    )


async def close_by_id(conn: Connection, incident_id: int) -> int | None:
    return await conn.fetchval(
        "UPDATE incidents SET status = 'closed' WHERE id = $1 AND status = 'open' RETURNING host_id",
        incident_id,
    )


async def get_incident(conn: Connection, incident_id: int) -> Record | None:
    return await conn.fetchrow("SELECT * FROM v_incident_details WHERE id = $1", incident_id)


async def list_incidents(conn: Connection, user_id: int, is_admin: bool, status: str | None,
                         host_id: int | None, project_id: int | None, limit: int, offset: int) -> list[Record]:
    return await conn.fetch(LIST_SQL, user_id, is_admin, status, host_id, project_id, limit, offset)


async def checks_during(conn: Connection, incident_id: int, limit: int = 100) -> list[Record]:
    return await conn.fetch(
        """SELECT c.status, c.response_ms, c.error_text, c.checked_at
             FROM incidents i JOIN check_results c ON c.host_id = i.host_id
            WHERE i.id = $1 AND c.checked_at >= i.opened_at - INTERVAL '1 minute'
              AND c.checked_at <= COALESCE(i.closed_at, now()) + INTERVAL '1 minute'
            ORDER BY c.checked_at DESC LIMIT $2""",
        incident_id, limit,
    )


async def open_count(conn: Connection, user_id: int, is_admin: bool) -> int:
    return await conn.fetchval(
        """SELECT count(*) FROM incidents i JOIN hosts h ON h.id = i.host_id
            WHERE i.status = 'open'
              AND ($2 OR h.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))""",
        user_id, is_admin,
    )
