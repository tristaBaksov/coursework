"""SQL-запросы для уведомлений."""
from asyncpg import Connection, Record


async def create_for_recipients(conn: Connection, host_id: int, incident_id: int | None,
                                kind: str, message: str) -> list[Record]:
    """Создаёт уведомления всем получателям хоста; повторы по тому же инциденту игнорируются."""
    return await conn.fetch(
        """INSERT INTO notifications (user_id, incident_id, kind, message)
           SELECT r.user_id, $2, $3, $4 FROM fn_incident_recipients($1) r
           ON CONFLICT (user_id, incident_id, kind) DO NOTHING
           RETURNING user_id, (SELECT email FROM users WHERE id = user_id) AS email""",
        host_id, incident_id, kind, message,
    )


async def create_for_user(conn: Connection, user_id: int, kind: str, message: str,
                          incident_id: int | None = None) -> Record | None:
    return await conn.fetchrow(
        """INSERT INTO notifications (user_id, incident_id, kind, message) VALUES ($1, $2, $3, $4)
           ON CONFLICT DO NOTHING
           RETURNING user_id, (SELECT email FROM users WHERE id = $1) AS email""",
        user_id, incident_id, kind, message,
    )


async def create_for_admins(conn: Connection, message: str) -> list[Record]:
    return await conn.fetch(
        """INSERT INTO notifications (user_id, kind, message)
           SELECT u.id, 'info', $1 FROM users u JOIN roles r ON r.id = u.role_id
            WHERE r.name = 'admin' AND NOT u.is_blocked
           RETURNING user_id, (SELECT email FROM users WHERE id = user_id) AS email""",
        message,
    )


async def list_for_user(conn: Connection, user_id: int, only_unread: bool, limit: int) -> list[Record]:
    return await conn.fetch(
        """SELECT n.id, n.kind, n.message, n.is_read, n.created_at, n.incident_id, i.host_id
             FROM notifications n LEFT JOIN incidents i ON i.id = n.incident_id
            WHERE n.user_id = $1 AND (NOT $2 OR NOT n.is_read)
            ORDER BY n.created_at DESC, n.id DESC LIMIT $3""",
        user_id, only_unread, limit,
    )


async def unread_count(conn: Connection, user_id: int) -> int:
    return await conn.fetchval("SELECT count(*) FROM notifications WHERE user_id = $1 AND NOT is_read", user_id)


async def mark_read(conn: Connection, user_id: int, notification_id: int) -> bool:
    result = await conn.execute(
        "UPDATE notifications SET is_read = TRUE WHERE id = $1 AND user_id = $2", notification_id, user_id
    )
    return result == "UPDATE 1"


async def mark_all_read(conn: Connection, user_id: int) -> int:
    result = await conn.execute(
        "UPDATE notifications SET is_read = TRUE WHERE user_id = $1 AND NOT is_read", user_id
    )
    return int(result.split()[-1])
