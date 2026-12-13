import asyncio

from app.services import healthcheck_service, probes
from app.services.probes import ProbeResult
from tests.conftest import host_id_by_name


async def fresh_host(client, admin, name: str, ip: str = "10.99.0.1") -> dict:
    projects = (await client.get("/api/projects", headers=admin)).json()
    pid = next(p["id"] for p in projects if p["name"] == "Сайт компании")
    body = {"name": name, "ip_address": ip, "type": "virtual", "cpu": 1, "ram_gb": 1, "storage_gb": 10,
            "project_id": pid, "environment_id": 3, "responsible_user_id": 2,
            "health_check": {"method": "icmp", "interval_seconds": 60, "timeout_seconds": 1, "enabled": True}}
    r = await client.post("/api/hosts", json=body, headers=admin)
    assert r.status_code == 201, r.text
    h = r.json()
    return {"id": h["id"], "name": h["name"], "ip": h["ip_address"], "method": "icmp", "timeout_seconds": 1,
            "port": None, "http_url": None}


async def open_incidents(pool, host_id):
    return await pool.fetchval("SELECT count(*) FROM incidents WHERE host_id = $1 AND status = 'open'", host_id)


async def notifications(pool, host_id):
    return await pool.fetchval(
        "SELECT count(*) FROM notifications n JOIN incidents i ON i.id = n.incident_id WHERE i.host_id = $1", host_id)


async def test_down_creates_single_incident_without_duplicate_notifications(client, admin, pool):
    host = await fresh_host(client, admin, "hc-down-01")
    down = ProbeResult(False, error="ICMP: нет ответа")
    async with pool.acquire() as conn:
        first = await healthcheck_service.apply_result(conn, host, down)
        sent = await notifications(pool, host["id"])
        second = await healthcheck_service.apply_result(conn, host, down)
    assert first["event"] == "incident_opened" and second["incident_id"] is None
    assert await open_incidents(pool, host["id"]) == 1
    assert sent >= 2  # ответственный + администратор
    assert await notifications(pool, host["id"]) == sent
    assert await pool.fetchval("SELECT status FROM hosts WHERE id = $1", host["id"]) == "DOWN"


async def test_parallel_checks_create_one_incident(client, admin, pool):
    host = await fresh_host(client, admin, "hc-race-01")

    async def one():
        async with pool.acquire() as conn:
            return await healthcheck_service.apply_result(conn, host, ProbeResult(False, error="timeout"))

    results = await asyncio.gather(*(one() for _ in range(8)))
    assert sum(1 for r in results if r["incident_id"]) == 1
    assert await open_incidents(pool, host["id"]) == 1


async def test_recovery_closes_incident(client, admin, pool):
    host = await fresh_host(client, admin, "hc-recover-01")
    async with pool.acquire() as conn:
        await healthcheck_service.apply_result(conn, host, ProbeResult(False, error="timeout"))
        result = await healthcheck_service.apply_result(conn, host, ProbeResult(True, 3.5))
    assert result["event"] == "incident_closed"
    row = await pool.fetchrow("SELECT status, closed_at FROM incidents WHERE id = $1", result["incident_id"])
    assert row["status"] == "closed" and row["closed_at"] is not None  # closed_at проставил триггер
    assert await pool.fetchval("SELECT status FROM hosts WHERE id = $1", host["id"]) == "UP"
    kinds = await pool.fetch("SELECT DISTINCT kind FROM notifications WHERE incident_id = $1", result["incident_id"])
    assert {k["kind"] for k in kinds} == {"incident_opened", "incident_closed"}


async def test_failing_host_does_not_stop_others(client, admin, pool, monkeypatch):
    good = await fresh_host(client, admin, "hc-good-01", "10.99.0.2")
    bad = await fresh_host(client, admin, "hc-bad-01", "10.99.0.3")

    async def fake_probe(method, ip, port, url, timeout):
        if ip == bad["ip"]:
            raise RuntimeError("сломанный хост")
        return ProbeResult(True, 1.0)

    monkeypatch.setattr(healthcheck_service, "run_probe", fake_probe)
    results = await healthcheck_service.check_hosts(pool, [bad, good])
    by_id = {r["host_id"]: r for r in results}
    assert by_id[good["id"]]["status"] == "UP"
    assert by_id[bad["id"]]["status"] == "DOWN"
    assert "RuntimeError" in by_id[bad["id"]]["error"]


async def test_real_probes():
    assert (await probes.icmp_probe("127.0.0.1", 2)).ok
    closed = await probes.tcp_probe("127.0.0.1", 1, 2)
    assert not closed.ok and closed.error
    assert not (await probes.icmp_probe("192.0.2.1", 1)).ok


def test_ping_command_per_os(monkeypatch):
    monkeypatch.setattr(probes, "IS_WINDOWS", True)
    assert probes.ping_command("10.0.0.1", 2) == ["ping", "-n", "1", "-w", "2000", "10.0.0.1"]
    monkeypatch.setattr(probes, "IS_WINDOWS", False)
    assert probes.ping_command("10.0.0.1", 2) == ["ping", "-c", "1", "-W", "2", "10.0.0.1"]
    assert probes.parse_ping_output("64 bytes from 10.0.0.1: icmp_seq=1 ttl=64 time=0.045 ms", 0) == (True, 0.045)


async def test_check_now_endpoint(client, admin, devops1):
    host_id = await host_id_by_name(client, admin, "web-prod-02")
    r = await client.post(f"/api/hosts/{host_id}/check", headers=devops1)
    assert r.status_code == 200 and r.json()["status"] == "DOWN"


async def test_manual_incident_conflict(client, admin):
    host_id = await host_id_by_name(client, admin, "web-prod-02")  # уже есть открытый инцидент
    r = await client.post("/api/incidents", json={"host_id": host_id, "description": "Ручная регистрация"}, headers=admin)
    assert r.status_code == 409


async def test_demo_probe_toggle_triggers_notifications(client, admin):
    assert (await client.get("/demo/probe")).status_code == 200
    assert (await client.get("/api/demo/probe", headers=admin)).json() == {"up": True}

    down = await client.post("/api/demo/probe/toggle", params={"up": "false"}, headers=admin)
    assert down.status_code == 200 and down.json()["up"] is False and down.json()["checked"] >= 1
    assert any(r["event"] == "incident_opened" for r in down.json()["results"])
    assert (await client.get("/demo/probe")).status_code == 503

    up = await client.post("/api/demo/probe/toggle", params={"up": "true"}, headers=admin)
    assert up.status_code == 200 and up.json()["up"] is True and up.json()["checked"] >= 1
    assert any(r["event"] == "incident_closed" for r in up.json()["results"])
    assert (await client.get("/demo/probe")).status_code == 200


async def test_send_test_notification(client, admin):
    before = (await client.get("/api/notifications", headers=admin)).json()["unread"]
    r = await client.post("/api/notifications/test", headers=admin)
    assert r.status_code == 200 and r.json()["email"] == "admin@hostmonitor.local"
    after = (await client.get("/api/notifications", headers=admin)).json()
    assert after["unread"] == before + 1
    assert "Тестовое уведомление HostMonitor" in after["items"][0]["message"]
