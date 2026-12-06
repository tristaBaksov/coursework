from tests.conftest import host_id_by_name

NEW_HOST = {"name": "perm-test-01", "ip_address": "10.20.30.40", "type": "virtual", "cpu": 2, "ram_gb": 4,
            "storage_gb": 40, "environment_id": 1}


async def project_id(client, headers, name):
    projects = (await client.get("/api/projects", headers=headers)).json()
    return next(p["id"] for p in projects if p["name"] == name)


async def test_support_is_read_only(client, support, admin):
    pid = await project_id(client, admin, "Сайт компании")
    r = await client.post("/api/hosts", json=NEW_HOST | {"project_id": pid}, headers=support)
    assert r.status_code == 403
    host_id = await host_id_by_name(client, support, "web-prod-01")
    assert (await client.delete(f"/api/hosts/{host_id}", headers=support)).status_code == 403
    assert (await client.get("/api/incidents", headers=support)).status_code == 200


async def test_support_does_not_see_foreign_project(client, support, admin):
    hosts = (await client.get("/api/hosts", params={"limit": 1000}, headers=support)).json()["items"]
    assert all(h["project_name"] != "Платёжный шлюз" for h in hosts)
    foreign = await host_id_by_name(client, admin, "pay-gw-prod-01")
    assert (await client.get(f"/api/hosts/{foreign}", headers=support)).status_code == 403


async def test_devops_cannot_edit_foreign_project_host(client, devops1, admin):
    foreign = await host_id_by_name(client, admin, "pay-gw-prod-01")
    host = (await client.get(f"/api/hosts/{foreign}", headers=admin)).json()
    body = {k: host[k] for k in ("name", "ip_address", "type", "cpu", "ram_gb", "storage_gb", "project_id",
                                 "environment_id", "location")} | {"cpu": 64}
    r = await client.put(f"/api/hosts/{foreign}", json=body, headers=devops1)
    assert r.status_code == 403
    assert (await client.delete(f"/api/hosts/{foreign}", headers=devops1)).status_code == 403
    pay = await project_id(client, admin, "Платёжный шлюз")
    assert (await client.post("/api/hosts", json=NEW_HOST | {"project_id": pay}, headers=devops1)).status_code == 403


async def test_devops_crud_in_own_project(client, devops1):
    pid = await project_id(client, devops1, "Сайт компании")
    r = await client.post("/api/hosts", json=NEW_HOST | {"project_id": pid, "ip_address": "localhost"}, headers=devops1)
    assert r.status_code == 201, r.text
    host = r.json()
    assert host["ip_address"] == "127.0.0.1" and host["status"] == "UNKNOWN"
    body = {k: host[k] for k in ("name", "ip_address", "type", "project_id", "environment_id")} | \
        {"cpu": 8, "ram_gb": 16, "storage_gb": 80, "health_check": {"method": "tcp", "port": 22, "interval_seconds": 30,
                                                                    "timeout_seconds": 2, "enabled": True}}
    r = await client.put(f"/api/hosts/{host['id']}", json=body, headers=devops1)
    assert r.status_code == 200 and r.json()["cpu"] == 8 and r.json()["check_method"] == "tcp"
    assert (await client.delete(f"/api/hosts/{host['id']}", headers=devops1)).status_code == 200
    assert (await client.get(f"/api/hosts/{host['id']}", headers=devops1)).status_code == 404


async def test_admin_only_endpoints(client, devops1, support):
    for headers in (devops1, support):
        assert (await client.post("/api/projects", json={"name": "X"}, headers=headers)).status_code == 403
        assert (await client.get("/api/audit", headers=headers)).status_code == 403
        assert (await client.post("/api/users", json={}, headers=headers)).status_code in (403, 422)
    assert (await client.get("/api/users", headers=support)).status_code == 403


async def test_host_validation(client, admin):
    pid = await project_id(client, admin, "Сайт компании")
    bad_ip = await client.post("/api/hosts", json=NEW_HOST | {"project_id": pid, "ip_address": "999.1.1.1"}, headers=admin)
    assert bad_ip.status_code == 422 and "IP" in bad_ip.json()["detail"]
    bad_hc = await client.post("/api/hosts", headers=admin, json=NEW_HOST | {
        "project_id": pid, "health_check": {"method": "tcp", "interval_seconds": 30, "timeout_seconds": 5}})
    assert bad_hc.status_code == 422


async def test_search_and_filters(client, admin):
    r = await client.get("/api/hosts", params={"search": "192.0.2"}, headers=admin)
    assert r.status_code == 200 and r.json()["total"] >= 4
    assert all(h["ip_address"].startswith("192.0.2") for h in r.json()["items"])
    envs = (await client.get("/api/environments", headers=admin)).json()
    prod = next(e["id"] for e in envs if e["name"] == "production")
    pid = await project_id(client, admin, "Сайт компании")
    items = (await client.get("/api/hosts", params={"project_id": pid, "environment_id": prod}, headers=admin)).json()["items"]
    assert items and all(h["project_id"] == pid and h["environment_id"] == prod for h in items)


async def test_sql_injection_is_harmless(client, admin):
    payloads = ["'; DROP TABLE hosts; --", "%' OR '1'='1", "\\", "_"]
    for p in payloads:
        r = await client.get("/api/hosts", params={"search": p}, headers=admin)
        assert r.status_code == 200
        assert r.json()["total"] == 0
    # неизвестное поле сортировки заменяется значением из белого списка, длинное — отклоняется валидацией
    r = await client.get("/api/hosts", params={"sort": "id;DROP TABLE x", "direction": "asc"}, headers=admin)
    assert r.status_code == 200
    r = await client.get("/api/hosts", params={"sort": "name; DROP TABLE hosts; --"}, headers=admin)
    assert r.status_code == 422
    assert (await client.get("/api/hosts", params={"direction": "desc; --"}, headers=admin)).status_code == 422
    assert (await client.get("/api/hosts", headers=admin)).json()["total"] > 0
