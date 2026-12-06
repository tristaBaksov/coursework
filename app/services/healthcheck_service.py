"""Health Check по схеме алгоритма (рисунок 2.4 записки)."""
import asyncio
import logging

from asyncpg import Connection, Pool

from app.core.config import get_settings
from app.repositories import checks_repo, hosts_repo, incidents_repo
from app.services import notification_service
from app.services.probes import ProbeResult, run_probe

log = logging.getLogger("hostmonitor.healthcheck")


async def record_result(conn: Connection, host: dict, result: ProbeResult) -> tuple:
    """Одна транзакция: запись результата, открытие или закрытие инцидента, уведомления."""
    status, emails = ("UP" if result.ok else "DOWN"), []
    async with conn.transaction():
        await checks_repo.insert_result(conn, host["id"], status, host["method"], result.response_ms, result.error)
        if result.ok:
            incident_id = await incidents_repo.close_open_incident(conn, host["id"])
            kind, message = "incident_closed", f"Хост «{host['name']}» ({host['ip']}) снова доступен."
        else:
            incident_id = await incidents_repo.open_incident(conn, host["id"], f"Хост недоступен. {result.error}")
            kind, message = "incident_opened", f"Хост «{host['name']}» ({host['ip']}) недоступен: {result.error}"
        if incident_id is not None:
            emails = await notification_service.notify_incident(conn, host["id"], incident_id, kind, message)
    return status, incident_id, kind, message, emails


async def apply_result(conn: Connection, host: dict, result: ProbeResult) -> dict:
    """Обрабатывает результат проверки; письма отправляются после фиксации транзакции."""
    status, incident_id, kind, message, emails = await record_result(conn, host, result)
    if incident_id is not None:
        notification_service.schedule_email(emails, kind, message)
        log.info("Инцидент %s по хосту %s: %s", incident_id, host["name"], kind)
    return {"host_id": host["id"], "status": status, "response_ms": result.response_ms,
            "error": result.error, "incident_id": incident_id, "event": kind if incident_id else None}


async def check_one(pool: Pool, host: dict, semaphore: asyncio.Semaphore) -> dict:
    async with semaphore:
        try:
            result = await run_probe(host["method"], host["ip"], host["port"], host["http_url"],
                                     host["timeout_seconds"])
        except Exception as exc:  # некорректный хост не должен прерывать проверку остальных
            log.warning("Ошибка проверки хоста %s: %s", host.get("name"), exc)
            result = ProbeResult(False, error=f"Ошибка проверки: {exc.__class__.__name__}")
    async with pool.acquire() as conn:
        return await apply_result(conn, host, result)


async def check_hosts(pool: Pool, hosts: list[dict]) -> list[dict]:
    semaphore = asyncio.Semaphore(get_settings().healthcheck_concurrency)
    outcomes = await asyncio.gather(*(check_one(pool, h, semaphore) for h in hosts), return_exceptions=True)
    results = []
    for host, outcome in zip(hosts, outcomes):
        if isinstance(outcome, BaseException):
            log.error("Проверка хоста %s завершилась ошибкой: %r", host.get("name"), outcome)
            results.append({"host_id": host["id"], "status": "ERROR", "error": str(outcome)})
        else:
            results.append(outcome)
    return results


async def run_due_checks(pool: Pool) -> list[dict]:
    """Итерация планировщика: проверяет хосты, у которых наступил срок проверки."""
    async with pool.acquire() as conn:
        hosts = [dict(r) for r in await hosts_repo.due_for_check(conn)]
    if not hosts:
        return []
    results = await check_hosts(pool, hosts)
    down = sum(1 for r in results if r["status"] != "UP")
    log.info("Health Check: проверено %d хостов, недоступно %d", len(results), down)
    return results


async def check_now(pool: Pool, host_ids: list[int] | None, project_ids: list[int] | None) -> list[dict]:
    """«Проверить сейчас»: один хост проверяется всегда, «все хосты» — только с включённой проверкой."""
    timeout = get_settings().healthcheck_default_timeout
    async with pool.acquire() as conn:
        rows = await hosts_repo.check_targets(conn, host_ids, project_ids, timeout, host_ids is None)
    return await check_hosts(pool, [dict(r) for r in rows])


async def cleanup_history(pool: Pool) -> int:
    async with pool.acquire() as conn:
        return await checks_repo.delete_older_than(conn, get_settings().healthcheck_retention_days)
