"""SQL-запросы для журнала действий."""
from asyncpg import Connection, Record

LIST_SQL = """
SELECT a.id, a.user_id, u.login AS user_login, u.full_name AS user_name, a.action, a.entity,
       a.entity_id, a.details, host(a.ip_address) AS ip_address, a.created_at,
       count(*) OVER () AS total_count
  FROM audit_log a LEFT JOIN users u ON u.id = a.user_id
 WHERE ($1::text IS NULL OR a.entity = $1)
   AND ($2::int IS NULL OR a.user_id = $2)
   AND ($3::text IS NULL OR a.action ILIKE $3)
 ORDER BY a.created_at DESC, a.id DESC
 LIMIT $4 OFFSET $5"""


async def write(conn: Connection, user_id: int | None, action: str, entity: str,
                entity_id: int | None = None, details: dict | None = None, ip: str | None = None) -> None:
    await conn.execute(
        """INSERT INTO audit_log (user_id, action, entity, entity_id, details, ip_address)
           VALUES ($1, $2, $3, $4, $5, $6::inet)""",
        user_id, action, entity, entity_id, details, ip,
    )


async def list_entries(conn: Connection, entity: str | None, user_id: int | None, action: str | None,
                       limit: int, offset: int) -> list[Record]:
    action_like = f"%{action}%" if action else None
    return await conn.fetch(LIST_SQL, entity, user_id, action_like, limit, offset)


async def recent_events(conn: Connection, user_id: int, is_admin: bool, limit: int) -> list[Record]:
    """Последние события для дашборда: инциденты и смены статусов по доступным проектам."""
    return await conn.fetch(
        """SELECT i.id, 'incident' AS kind, i.status, i.host_id, h.name AS host_name,
                  i.description, GREATEST(i.opened_at, COALESCE(i.closed_at, i.opened_at)) AS at
             FROM incidents i JOIN hosts h ON h.id = i.host_id
            WHERE $2 OR h.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1)
            ORDER BY at DESC LIMIT $3""",
        user_id, is_admin, limit,
    )
