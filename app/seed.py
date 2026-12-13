"""Тестовые данные: python -m app.seed [--force | --if-empty]

--force     очистить все таблицы и заполнить заново;
--if-empty  заполнить только пустую базу (используется при старте контейнера).
"""
import asyncio
import json
import sys
from datetime import timedelta

import asyncpg

from app.core.config import get_settings
from app.core.security import generate_api_token, hash_password
from app.db.migrate import migrate

ROLES = [("admin", "Администратор"), ("devops", "DevOps-инженер"), ("support", "Специалист службы поддержки")]
ENVIRONMENTS = [("development", "Разработка"), ("staging", "Тестирование"), ("production", "Продакшен")]

# Демо-пароли (только для учебного стенда!)
USERS = [
    ("admin", "admin@hostmonitor.local", "Иванов Алексей Петрович", "admin", "Admin123!"),
    ("devops1", "devops1@hostmonitor.local", "Петров Сергей Игоревич", "devops", "Devops123!"),
    ("devops2", "devops2@hostmonitor.local", "Смирнова Анна Викторовна", "devops", "Devops234!"),
    ("support1", "support1@hostmonitor.local", "Кузнецова Мария Олеговна", "support", "Support123!"),
]

PROJECTS = [
    ("Сайт компании", "Корпоративный сайт, лендинги и CMS"),
    ("Мобильное приложение", "Backend API и сервисы push-уведомлений мобильного приложения"),
    ("Платёжный шлюз", "Обработка платежей, интеграция с банками"),
    ("Внутренний портал", "Корпоративный портал, каталог LDAP, резервное копирование"),
]

MEMBERS = {
    "devops1": ["Сайт компании", "Мобильное приложение"],
    "devops2": ["Платёжный шлюз", "Внутренний портал"],
    "support1": ["Сайт компании", "Мобильное приложение", "Внутренний портал"],
}

# name, ip, type, cpu, ram, disk, project, env, responsible, location, method, port, url, enabled, history
HOSTS = [
    ("web-prod-01", "127.0.0.1", "virtual", 4, 8, 120, "Сайт компании", "production", "devops1", "DC-Минск, стойка A1", "icmp", None, None, True, "good"),
    ("web-prod-02", "192.0.2.10", "virtual", 4, 8, 120, "Сайт компании", "production", "devops1", "DC-Минск, стойка A1", "icmp", None, None, True, "down"),
    ("web-stage-01", "127.0.0.1", "virtual", 2, 4, 60, "Сайт компании", "staging", "devops1", "DC-Минск, стойка B2", "http", 8000, "http://127.0.0.1:8000/demo/probe", True, "flaky"),
    ("web-dev-01", "127.0.0.1", "container", 1, 2, 20, "Сайт компании", "development", "devops1", "k8s-dev / ns web", "tcp", 8000, None, True, "good"),
    ("db-prod-01", "192.0.2.20", "physical", 32, 128, 4000, "Сайт компании", "production", "devops1", "DC-Минск, стойка A3", "tcp", 5432, None, True, "down"),
    ("api-prod-01", "127.0.0.1", "virtual", 8, 16, 200, "Мобильное приложение", "production", "devops1", "Облако, зона by-1", "icmp", None, None, True, "good"),
    ("api-prod-02", "192.0.2.30", "virtual", 8, 16, 200, "Мобильное приложение", "production", "devops1", "Облако, зона by-2", "icmp", None, None, True, "down"),
    ("push-stage-01", "127.0.0.1", "container", 2, 2, 10, "Мобильное приложение", "staging", "devops1", "k8s-stage / ns push", "tcp", 1, None, True, "down"),
    ("api-dev-01", "127.0.0.1", "container", 2, 4, 30, "Мобильное приложение", "development", "devops1", "k8s-dev / ns api", "http", None, "http://127.0.0.1:8000/api/health", True, "good"),
    ("redis-prod-01", "198.51.100.7", "virtual", 4, 32, 100, "Мобильное приложение", "production", None, "Облако, зона by-1", "tcp", 6379, None, False, "none"),
    ("pay-gw-prod-01", "127.0.0.1", "physical", 16, 64, 1000, "Платёжный шлюз", "production", "devops2", "DC-Минск, защищённый сегмент", "icmp", None, None, True, "flaky"),
    ("pay-gw-prod-02", "192.0.2.40", "physical", 16, 64, 1000, "Платёжный шлюз", "production", "devops2", "DC-Гомель, резерв", "icmp", None, None, True, "down"),
    ("pay-db-stage-01", "127.0.0.1", "virtual", 8, 32, 500, "Платёжный шлюз", "staging", "devops2", "DC-Минск, стойка C1", "tcp", 8000, None, True, "good"),
    ("pay-worker-dev-01", "127.0.0.1", "container", 2, 4, 20, "Платёжный шлюз", "development", "devops2", "k8s-dev / ns pay", "icmp", None, None, True, "good"),
    ("portal-prod-01", "127.0.0.1", "virtual", 4, 16, 250, "Внутренний портал", "production", "devops2", "DC-Минск, стойка B1", "icmp", None, None, True, "good"),
    ("portal-stage-01", "203.0.113.5", "virtual", 2, 8, 100, "Внутренний портал", "staging", "devops2", "DC-Минск, стойка B4", "http", None, "http://203.0.113.5/", True, "down"),
    ("ldap-prod-01", "192.0.2.50", "physical", 8, 32, 500, "Внутренний портал", "production", "devops2", "DC-Минск, стойка A2", "tcp", 389, None, True, "down"),
    ("backup-dev-01", "127.0.0.1", "physical", 4, 16, 8000, "Внутренний портал", "development", None, "DC-Минск, стойка D1", "icmp", None, None, False, "none"),
]

# История за 7 дней с шагом 30 минут; для «нестабильных» хостов — два прошлых сбоя
HISTORY_SQL = """
INSERT INTO check_results (host_id, status, method, response_ms, error_text, checked_at)
SELECT $1, s.status, $2,
       CASE WHEN s.status = 'UP' THEN round((random() * 40 + 0.5)::numeric, 2) END,
       CASE WHEN s.status = 'DOWN' THEN 'Хост не ответил за отведённое время' END,
       s.ts
  FROM (SELECT ts,
               CASE WHEN $3 = 'down' AND ts > now() - interval '3 hours' THEN 'DOWN'
                    WHEN $3 = 'flaky' AND (ts BETWEEN now() - interval '5 days' AND now() - interval '5 days' + interval '90 minutes'
                                        OR ts BETWEEN now() - interval '2 days' AND now() - interval '2 days' + interval '40 minutes') THEN 'DOWN'
                    WHEN $3 = 'down' AND ts BETWEEN now() - interval '4 days' AND now() - interval '4 days' + interval '1 hour' THEN 'DOWN'
                    ELSE 'UP' END AS status
          FROM generate_series(now() - interval '7 days', now() - interval '5 minutes', interval '30 minutes') ts) s
 ORDER BY s.ts"""

TABLES = ("api_tokens, access_requests, audit_log, notifications, check_results, health_check_settings, "
          "incidents, hosts, user_projects, refresh_sessions, environments, projects, users, roles")


async def insert_reference(conn: asyncpg.Connection) -> None:
    await conn.executemany("INSERT INTO roles (name, title) VALUES ($1, $2)", ROLES)
    await conn.executemany("INSERT INTO environments (name, title) VALUES ($1, $2)", ENVIRONMENTS)


async def insert_users(conn: asyncpg.Connection) -> dict[str, int]:
    ids = {}
    for login, email, name, role, password in USERS:
        ids[login] = await conn.fetchval(
            """INSERT INTO users (login, email, password_hash, full_name, role_id)
               VALUES ($1, $2, $3, $4, (SELECT id FROM roles WHERE name = $5)) RETURNING id""",
            login, email, hash_password(password), name, role)
    return ids


async def insert_projects(conn: asyncpg.Connection, users: dict[str, int]) -> dict[str, int]:
    ids = {name: await conn.fetchval("INSERT INTO projects (name, description) VALUES ($1, $2) RETURNING id",
                                     name, desc) for name, desc in PROJECTS}
    for login, names in MEMBERS.items():
        await conn.executemany("INSERT INTO user_projects (user_id, project_id) VALUES ($1, $2)",
                               [(users[login], ids[n]) for n in names])
    return ids


async def insert_hosts(conn: asyncpg.Connection, users: dict, projects: dict) -> dict[str, tuple]:
    envs = {r["name"]: r["id"] for r in await conn.fetch("SELECT id, name FROM environments")}
    hosts = {}
    for (name, ip, typ, cpu, ram, disk, project, env, resp, loc, method, port, url, enabled, hist) in HOSTS:
        host_id = await conn.fetchval(
            """INSERT INTO hosts (name, ip_address, type, cpu, ram_gb, storage_gb, project_id, environment_id,
                                  responsible_user_id, location) VALUES ($1,$2::inet,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING id""",
            name, ip, typ, cpu, ram, disk, projects[project], envs[env], users.get(resp), loc)
        await conn.execute(
            """INSERT INTO health_check_settings (host_id, method, interval_seconds, timeout_seconds, port, http_url, enabled)
               VALUES ($1, $2, $3, 2, $4, $5, $6)""",
            host_id, method, get_settings().healthcheck_default_interval, port, url, enabled)
        hosts[name] = (host_id, method, hist)
    return hosts


async def insert_history(conn: asyncpg.Connection, hosts: dict) -> None:
    for name, (host_id, method, hist) in hosts.items():
        if hist != "none":
            await conn.execute(HISTORY_SQL, host_id, method, hist)


async def insert_incidents(conn: asyncpg.Connection, hosts: dict, users: dict) -> None:
    for name, (host_id, _, hist) in hosts.items():
        if hist == "flaky":
            for start, minutes in ((timedelta(days=5), 90), (timedelta(days=2), 40)):
                await conn.execute(
                    """INSERT INTO incidents (host_id, description, status, opened_at, closed_at)
                       VALUES ($1, $2, 'closed', now() - $3::interval, now() - $3::interval + make_interval(mins => $4))""",
                    host_id, f"Хост {name} не отвечал на проверки", start, minutes)
        if hist == "down":
            await conn.execute(
                """INSERT INTO incidents (host_id, description, status, opened_at, closed_at)
                   VALUES ($1, $2, 'closed', now() - interval '4 days', now() - interval '4 days' + interval '1 hour')""",
                host_id, f"Плановые работы на {name} без предупреждения")
            incident_id = await conn.fetchval(
                """INSERT INTO incidents (host_id, description, opened_at)
                   VALUES ($1, $2, now() - interval '3 hours') RETURNING id""",
                host_id, f"Хост {name} недоступен: нет ответа на проверку")
            await conn.execute(
                """INSERT INTO notifications (user_id, incident_id, kind, message, created_at)
                   SELECT r.user_id, $2, 'incident_opened', $3, now() - interval '3 hours'
                     FROM fn_incident_recipients($1) r""",
                host_id, incident_id, f"Хост «{name}» недоступен")
    await conn.execute(
        """INSERT INTO incidents (host_id, description, source, created_by, status, opened_at, closed_at)
           VALUES ($1, 'Плановое обновление ОС, кратковременная недоступность', 'manual', $2, 'closed',
                   now() - interval '6 days', now() - interval '6 days' + interval '20 minutes')""",
        hosts["portal-prod-01"][0], users["devops2"])


async def insert_requests(conn: asyncpg.Connection, users: dict) -> None:
    rows = [
        ("Отдел маркетинга (Ольга Н.)", "olga@example.com", "Нужен доступ только на чтение к статусам сайта для дашборда", "new"),
        ("Бухгалтерия (Дмитрий К.)", "dk@example.com", "Интеграция 1С: запрос статуса платёжного шлюза", "sent_to_admin"),
        ("Служба безопасности", "sec@example.com", "Выгрузка списка хостов для аудита", "closed"),
    ]
    for author, email, desc, status in rows:
        request_id = await conn.fetchval(
            """INSERT INTO access_requests (author, contact_email, description, status, accepted_by)
               VALUES ($1, $2, $3, $4, $5) RETURNING id""", author, email, desc, status, users["support1"])
        if status == "sent_to_admin":
            _, token_hash, prefix = generate_api_token()
            await conn.execute(
                """INSERT INTO api_tokens (request_id, created_by, token_hash, token_prefix, status, sent_at)
                   VALUES ($1, $2, $3, $4, 'sent_to_admin', now())""", request_id, users["support1"], token_hash, prefix)
            await conn.execute(
                "INSERT INTO notifications (user_id, kind, message) VALUES ($1, 'info', $2)",
                users["admin"], f"Специалист поддержки направил токен {prefix}… по заявке #{request_id}")


async def insert_audit(conn: asyncpg.Connection, users: dict) -> None:
    await conn.executemany(
        """INSERT INTO audit_log (user_id, action, entity, entity_id, details, created_at)
           VALUES ($1, $2, $3, NULL, $4, now() - $5::interval)""",
        [(users["admin"], "seed", "system", {"note": "Загрузка тестовых данных"}, timedelta(days=7)),
         (users["devops1"], "login", "auth", None, timedelta(days=1)),
         (users["support1"], "login", "auth", None, timedelta(hours=2))])


async def seed(dsn: str | None = None, mode: str = "--if-empty") -> bool:
    await migrate(dsn, verbose=False)
    conn = await asyncpg.connect(dsn or get_settings().database_url)
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
    try:
        has_data = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM users)")
        if has_data and mode != "--force":
            print("В базе уже есть данные. Для перезаполнения: python -m app.seed --force")
            return False
        async with conn.transaction():
            await conn.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
            await insert_reference(conn)
            users = await insert_users(conn)
            projects = await insert_projects(conn, users)
            hosts = await insert_hosts(conn, users, projects)
            await insert_history(conn, hosts)
            await insert_incidents(conn, hosts, users)
            await insert_requests(conn, users)
            await insert_audit(conn, users)
        return True
    finally:
        await conn.close()


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "--if-empty"
    if mode not in ("--force", "--if-empty"):
        print(__doc__)
        sys.exit(2)
    if asyncio.run(seed(mode=mode)):
        print("Тестовые данные загружены. Демо-учётные записи:")
        for login, _, name, role, password in USERS:
            print(f"  {login:<10} / {password:<12} ({role})")


if __name__ == "__main__":
    main()
