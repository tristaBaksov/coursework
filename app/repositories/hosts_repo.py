"""SQL-запросы для хостов и настроек Health Check."""
from asyncpg import Connection, Record

# Белые списки для динамической сортировки: в SQL попадают только эти фрагменты
SORT_FIELDS = {
    "name": "v.name", "ip": "v.ip_address", "status": "v.status", "project": "v.project_name",
    "environment": "v.environment_id", "type": "v.type", "last_check": "v.last_check_at",
    "cpu": "v.cpu", "ram": "v.ram_gb", "id": "v.id",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

LIST_SQL = """
SELECT v.*, count(*) OVER () AS total_count
  FROM v_host_status v
 WHERE ($2::boolean OR v.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))
   AND ($3::int IS NULL OR v.project_id = $3)
   AND ($4::int IS NULL OR v.environment_id = $4)
   AND ($5::text IS NULL OR v.status = $5)
   AND ($6::text IS NULL OR v.name ILIKE $6 ESCAPE '\\' OR host(v.ip_address) LIKE $7 ESCAPE '\\')
 ORDER BY {order} NULLS LAST, v.id
 LIMIT $8 OFFSET $9"""

INSERT_SQL = """
INSERT INTO hosts (name, ip_address, type, cpu, ram_gb, storage_gb, project_id, environment_id,
                   responsible_user_id, location)
VALUES ($1, $2::inet, $3, $4, $5, $6, $7, $8, $9, $10)
RETURNING id"""

UPDATE_SQL = """
UPDATE hosts SET name = $2, ip_address = $3::inet, type = $4, cpu = $5, ram_gb = $6, storage_gb = $7,
       project_id = $8, environment_id = $9, responsible_user_id = $10, location = $11
 WHERE id = $1"""

UPSERT_HC_SQL = """
INSERT INTO health_check_settings (host_id, method, interval_seconds, timeout_seconds, port, http_url, enabled)
VALUES ($1, $2, $3, $4, $5, $6, $7)
ON CONFLICT (host_id) DO UPDATE
   SET method = EXCLUDED.method, interval_seconds = EXCLUDED.interval_seconds,
       timeout_seconds = EXCLUDED.timeout_seconds, port = EXCLUDED.port,
       http_url = EXCLUDED.http_url, enabled = EXCLUDED.enabled"""

DUE_SQL = """
SELECT h.id, h.name, host(h.ip_address) AS ip, hc.method, hc.timeout_seconds, hc.port, hc.http_url
  FROM hosts h JOIN health_check_settings hc ON hc.host_id = h.id
 WHERE hc.enabled
   AND (h.last_check_at IS NULL OR h.last_check_at + make_interval(secs => hc.interval_seconds) <= now())"""

TARGETS_SQL = """
SELECT h.id, h.name, host(h.ip_address) AS ip, COALESCE(hc.method, 'icmp') AS method,
       COALESCE(hc.timeout_seconds, $3) AS timeout_seconds, hc.port, hc.http_url
  FROM hosts h LEFT JOIN health_check_settings hc ON hc.host_id = h.id
 WHERE ($1::int[] IS NULL OR h.id = ANY($1::int[]))
   AND ($2::int[] IS NULL OR h.project_id = ANY($2::int[]))
   AND (NOT $4::boolean OR COALESCE(hc.enabled, FALSE))"""


def like_pattern(text: str, prefix_only: bool = False) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"{escaped}%" if prefix_only else f"%{escaped}%"


async def list_hosts(conn: Connection, user_id: int, is_admin: bool, project_id: int | None,
                     environment_id: int | None, status: str | None, search: str | None,
                     sort: str, direction: str, limit: int, offset: int) -> list[Record]:
    order = f"{SORT_FIELDS.get(sort, 'v.name')} {SORT_DIRECTIONS.get(direction, 'ASC')}"
    name_like = like_pattern(search) if search else None
    ip_like = like_pattern(search, prefix_only=True) if search else None
    return await conn.fetch(LIST_SQL.format(order=order), user_id, is_admin, project_id,
                            environment_id, status, name_like, ip_like, limit, offset)


async def get_host(conn: Connection, host_id: int) -> Record | None:
    return await conn.fetchrow("SELECT * FROM v_host_status WHERE id = $1", host_id)


async def get_project_ids(conn: Connection, host_ids: list[int]) -> list[Record]:
    return await conn.fetch("SELECT id, project_id FROM hosts WHERE id = ANY($1::int[])", host_ids)


async def insert_host(conn: Connection, h: dict) -> int:
    return await conn.fetchval(
        INSERT_SQL, h["name"], h["ip_address"], h["type"], h["cpu"], h["ram_gb"], h["storage_gb"],
        h["project_id"], h["environment_id"], h.get("responsible_user_id"), h.get("location"),
    )


async def update_host(conn: Connection, host_id: int, h: dict) -> bool:
    result = await conn.execute(
        UPDATE_SQL, host_id, h["name"], h["ip_address"], h["type"], h["cpu"], h["ram_gb"],
        h["storage_gb"], h["project_id"], h["environment_id"], h.get("responsible_user_id"), h.get("location"),
    )
    return result == "UPDATE 1"


async def delete_host(conn: Connection, host_id: int) -> bool:
    result = await conn.execute("DELETE FROM hosts WHERE id = $1", host_id)
    return result == "DELETE 1"


async def bulk_set_environment(conn: Connection, host_ids: list[int], environment_id: int) -> int:
    result = await conn.execute(
        "UPDATE hosts SET environment_id = $2 WHERE id = ANY($1::int[])", host_ids, environment_id
    )
    return int(result.split()[-1])


async def bulk_delete(conn: Connection, host_ids: list[int]) -> int:
    result = await conn.execute("DELETE FROM hosts WHERE id = ANY($1::int[])", host_ids)
    return int(result.split()[-1])


async def upsert_health_settings(conn: Connection, host_id: int, s: dict) -> None:
    await conn.execute(UPSERT_HC_SQL, host_id, s["method"], s["interval_seconds"], s["timeout_seconds"],
                       s.get("port"), s.get("http_url"), s["enabled"])


async def due_for_check(conn: Connection) -> list[Record]:
    return await conn.fetch(DUE_SQL)


async def check_targets(conn: Connection, host_ids: list[int] | None, project_ids: list[int] | None,
                        default_timeout: int, only_enabled: bool) -> list[Record]:
    return await conn.fetch(TARGETS_SQL, host_ids, project_ids, default_timeout, only_enabled)


async def status_counters(conn: Connection, user_id: int, is_admin: bool) -> Record:
    return await conn.fetchrow(
        """SELECT count(*) AS total,
                  count(*) FILTER (WHERE status = 'UP') AS up,
                  count(*) FILTER (WHERE status = 'DOWN') AS down,
                  count(*) FILTER (WHERE status = 'UNKNOWN') AS unknown
             FROM hosts
            WHERE $2 OR project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1)""",
        user_id, is_admin,
    )


async def name_exists(conn: Connection, project_id: int, name: str) -> bool:
    return await conn.fetchval(
        "SELECT EXISTS (SELECT 1 FROM hosts WHERE project_id = $1 AND lower(name) = lower($2))", project_id, name
    )


async def demo_probe_host_ids(conn: Connection) -> list[int]:
    rows = await conn.fetch(
        "SELECT host_id FROM health_check_settings WHERE http_url LIKE '%/demo/probe'"
    )
    return [r["host_id"] for r in rows]
