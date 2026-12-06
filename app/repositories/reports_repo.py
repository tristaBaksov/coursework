"""Аналитические запросы: агрегаты считаются в СУБД."""
from datetime import datetime

from asyncpg import Connection, Record

SCOPE = "($2::boolean OR project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))"

AVAILABILITY_SQL = """
SELECT r.*, rank() OVER (ORDER BY r.uptime_pct ASC NULLS LAST, r.downtime_seconds DESC) AS worst_rank
  FROM fn_availability_report($3, $4) r
  JOIN hosts h ON h.id = r.host_id
 WHERE ($2::boolean OR h.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))
 ORDER BY r.project_name, r.host_name"""

SUMMARY_SQL = """
SELECT count(*) AS hosts_total,
       sum(checks_total) AS checks_total,
       round(100.0 * sum(checks_up) / NULLIF(sum(checks_total), 0), 2) AS uptime_pct,
       sum(incidents_count) AS incidents_total,
       sum(downtime_seconds) AS downtime_seconds
  FROM fn_availability_report($3, $4) r JOIN hosts h ON h.id = r.host_id
 WHERE ($2::boolean OR h.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))"""

DAILY_SQL = """
SELECT date_trunc('day', c.checked_at)::date AS day,
       count(*) AS checks_total,
       round(100.0 * count(*) FILTER (WHERE c.status = 'UP') / count(*), 2) AS uptime_pct,
       round(avg(c.response_ms) FILTER (WHERE c.status = 'UP'), 2) AS avg_response_ms
  FROM check_results c JOIN hosts h ON h.id = c.host_id
 WHERE c.checked_at >= $3 AND c.checked_at < $4
   AND ($2::boolean OR h.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))
 GROUP BY 1 ORDER BY 1"""


async def availability(conn: Connection, user_id: int, is_admin: bool,
                       date_from: datetime, date_to: datetime) -> list[Record]:
    return await conn.fetch(AVAILABILITY_SQL, user_id, is_admin, date_from, date_to)


async def summary(conn: Connection, user_id: int, is_admin: bool,
                  date_from: datetime, date_to: datetime) -> Record:
    return await conn.fetchrow(SUMMARY_SQL, user_id, is_admin, date_from, date_to)


async def daily_uptime(conn: Connection, user_id: int, is_admin: bool,
                       date_from: datetime, date_to: datetime) -> list[Record]:
    return await conn.fetch(DAILY_SQL, user_id, is_admin, date_from, date_to)


async def distribution(conn: Connection, user_id: int, is_admin: bool) -> list[Record]:
    return await conn.fetch(
        f"SELECT * FROM v_host_distribution WHERE {SCOPE} ORDER BY project_name, environment_id",
        user_id, is_admin,
    )
