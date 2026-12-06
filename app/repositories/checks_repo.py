"""SQL-запросы для результатов проверок доступности."""
from datetime import datetime

from asyncpg import Connection, Record

HISTORY_SQL = """
SELECT c.id, c.host_id, h.name AS host_name, host(h.ip_address) AS ip_address, p.name AS project_name,
       c.status, c.method, c.response_ms, c.error_text, c.checked_at, count(*) OVER () AS total_count
  FROM check_results c
  JOIN hosts h ON h.id = c.host_id
  JOIN projects p ON p.id = h.project_id
 WHERE ($2::boolean OR h.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))
   AND ($3::int IS NULL OR c.host_id = $3)
   AND ($4::int IS NULL OR h.project_id = $4)
   AND ($5::text IS NULL OR c.status = $5)
   AND ($6::timestamptz IS NULL OR c.checked_at >= $6)
   AND ($7::timestamptz IS NULL OR c.checked_at < $7)
 ORDER BY c.checked_at DESC, c.id DESC
 LIMIT $8 OFFSET $9"""

# История состояний: только моменты смены статуса (оконная функция LAG)
TRANSITIONS_SQL = """
SELECT status, checked_at, response_ms, error_text
  FROM (SELECT c.*, lag(c.status) OVER (ORDER BY c.checked_at) AS prev_status
          FROM check_results c WHERE c.host_id = $1) t
 WHERE prev_status IS DISTINCT FROM status
 ORDER BY checked_at DESC
 LIMIT $2"""


async def insert_result(conn: Connection, host_id: int, status: str, method: str,
                        response_ms: float | None, error_text: str | None) -> int:
    return await conn.fetchval(
        """INSERT INTO check_results (host_id, status, method, response_ms, error_text)
           VALUES ($1, $2, $3, $4, $5) RETURNING id""",
        host_id, status, method, response_ms, error_text,
    )


async def history(conn: Connection, user_id: int, is_admin: bool, host_id: int | None,
                  project_id: int | None, status: str | None, date_from: datetime | None,
                  date_to: datetime | None, limit: int, offset: int) -> list[Record]:
    return await conn.fetch(HISTORY_SQL, user_id, is_admin, host_id, project_id, status,
                            date_from, date_to, limit, offset)


async def recent_for_host(conn: Connection, host_id: int, limit: int) -> list[Record]:
    return await conn.fetch(
        """SELECT status, method, response_ms, error_text, checked_at
             FROM check_results WHERE host_id = $1
            ORDER BY checked_at DESC LIMIT $2""",
        host_id, limit,
    )


async def status_transitions(conn: Connection, host_id: int, limit: int = 50) -> list[Record]:
    return await conn.fetch(TRANSITIONS_SQL, host_id, limit)


async def delete_older_than(conn: Connection, days: int) -> int:
    result = await conn.execute(
        "DELETE FROM check_results WHERE checked_at < now() - make_interval(days => $1)", days
    )
    return int(result.split()[-1])
