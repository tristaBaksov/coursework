"""Заявки и токены, экспорт/импорт, отчёты, уведомления."""
import io

from openpyxl import load_workbook


async def test_request_token_flow(client, support, admin):
    req = await client.post("/api/requests", headers=support,
                            json={"author": "Отдел продаж", "contact_email": "sales@example.com",
                                  "description": "Нужен доступ к статусам хостов"})
    assert req.status_code == 201
    issued = await client.post(f"/api/requests/{req.json()['id']}/token", headers=support)
    assert issued.status_code == 201
    token = issued.json()["token"]
    token_id = issued.json()["id"]
    assert (await client.get("/api/public/hosts", headers={"X-API-Token": token})).status_code == 401
    assert (await client.post(f"/api/tokens/{token_id}/send", headers=support)).status_code == 200
    assert (await client.post(f"/api/tokens/{token_id}/receive", headers=support)).status_code == 403
    assert (await client.post(f"/api/tokens/{token_id}/receive", headers=admin)).status_code == 200
    public = await client.get("/api/public/hosts", headers={"X-API-Token": token})
    assert public.status_code == 200 and len(public.json()) > 0
    tokens = (await client.get("/api/tokens", headers=admin)).json()
    assert all("token_hash" not in t for t in tokens)
    assert (await client.post(f"/api/tokens/{token_id}/revoke", headers=admin)).status_code == 200
    assert (await client.get("/api/public/hosts", headers={"X-API-Token": token})).status_code == 401
    assert (await client.delete(f"/api/tokens/{token_id}", headers=admin)).status_code == 200


async def test_export_hosts(client, admin):
    csv_resp = await client.get("/api/hosts/export", params={"fmt": "csv"}, headers=admin)
    assert csv_resp.status_code == 200
    text = csv_resp.content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("ID;Имя;IP-адрес")
    xlsx = await client.get("/api/hosts/export", params={"fmt": "xlsx"}, headers=admin)
    wb = load_workbook(io.BytesIO(xlsx.content))
    assert wb.active.max_row > 10


async def test_import_hosts(client, devops1):
    good = ("name;ip_address;type;cpu;ram_gb;storage_gb;project;environment;location;check_method;port;http_url\n"
            "imp-01;10.50.0.1;virtual;2;4;50;Сайт компании;production;DC;icmp;;\n"
            "imp-02;10.50.0.2;container;1;1;10;Мобильное приложение;staging;;tcp;443;\n")
    files = {"file": ("hosts.csv", good.encode("utf-8"), "text/csv")}
    dry = await client.post("/api/hosts/import", params={"dry_run": "true"}, files=files, headers=devops1)
    assert dry.json() == {"total": 2, "valid": 2, "created": 0, "errors": [], "dry_run": True}
    r = await client.post("/api/hosts/import", files={"file": ("h.csv", good.encode(), "text/csv")}, headers=devops1)
    assert r.json()["created"] == 2

    bad = ("name;ip_address;type;cpu;ram_gb;storage_gb;project;environment\n"
           "imp-03;300.1.1.1;virtual;2;4;50;Сайт компании;production\n"
           "imp-04;10.50.0.4;virtual;2;4;50;Платёжный шлюз;production\n"
           "imp-01;10.50.0.5;virtual;2;4;50;Сайт компании;production\n")
    r = await client.post("/api/hosts/import", files={"file": ("b.csv", bad.encode(), "text/csv")}, headers=devops1)
    body = r.json()
    assert body["created"] == 0 and [e["line"] for e in body["errors"]] == [2, 3, 4]


async def test_availability_report(client, admin):
    r = await client.get("/api/reports/availability", headers=admin)
    assert r.status_code == 200
    data = r.json()
    assert data["summary"]["checks_total"] > 0
    assert 0 <= data["summary"]["uptime_pct"] <= 100
    assert any(h["incidents_count"] > 0 for h in data["hosts"])
    xlsx = await client.get("/api/reports/availability/export", headers=admin)
    assert load_workbook(io.BytesIO(xlsx.content)).sheetnames[0] == "Сводка"
    bad = await client.get("/api/reports/availability", params={"date_from": "2026-02-01T00:00:00Z",
                                                                 "date_to": "2026-01-01T00:00:00Z"}, headers=admin)
    assert bad.status_code == 422


async def test_notifications(client, admin):
    data = (await client.get("/api/notifications", headers=admin)).json()
    assert data["unread"] > 0
    first = data["items"][0]["id"]
    assert (await client.post(f"/api/notifications/{first}/read", headers=admin)).status_code == 200
    r = await client.post("/api/notifications/read-all", headers=admin)
    assert r.status_code == 200
    assert (await client.get("/api/notifications/unread-count", headers=admin)).json()["unread"] == 0


async def test_project_members_transaction(client, admin):
    project = (await client.post("/api/projects", json={"name": "Тестовый проект"}, headers=admin)).json()
    users = (await client.get("/api/users", headers=admin)).json()
    ids = [u["id"] for u in users if u["login"] in ("devops1", "support1")]
    r = await client.put(f"/api/projects/{project['id']}/members", json={"user_ids": ids}, headers=admin)
    assert {m["login"] for m in r.json()["members"]} == {"devops1", "support1"}
    r = await client.put(f"/api/projects/{project['id']}/members", json={"user_ids": [ids[0], 999999]}, headers=admin)
    assert r.status_code == 409
    after = (await client.get(f"/api/projects/{project['id']}", headers=admin)).json()
    assert len(after["members"]) == 2  # транзакция откатилась целиком
    assert (await client.delete(f"/api/projects/{project['id']}", headers=admin)).status_code == 200


async def test_request_status_transitions(client, support):
    req = (await client.post("/api/requests", headers=support,
                             json={"author": "Отдел кадров", "description": "Заявка на доступ"})).json()
    rid = req["id"]
    assert (await client.post(f"/api/requests/{rid}/status", json={"status": "closed"}, headers=support)).status_code == 200
    # closed — терминальный статус: повторное закрытие и отклонение запрещены
    assert (await client.post(f"/api/requests/{rid}/status", json={"status": "closed"}, headers=support)).status_code == 409
    assert (await client.post(f"/api/requests/{rid}/status", json={"status": "rejected"}, headers=support)).status_code == 409
    # отклонить можно только новую заявку, закрыть — заявку с выпущенным токеном
    req2 = (await client.post("/api/requests", headers=support,
                              json={"author": "Бухгалтерия", "description": "Ещё одна заявка"})).json()
    assert (await client.post(f"/api/requests/{req2['id']}/token", headers=support)).status_code == 201
    assert (await client.post(f"/api/requests/{req2['id']}/status", json={"status": "rejected"}, headers=support)).status_code == 409
    assert (await client.post(f"/api/requests/{req2['id']}/status", json={"status": "closed"}, headers=support)).status_code == 200


async def test_reissue_revokes_previous_token(client, support, admin):
    req = (await client.post("/api/requests", headers=support,
                             json={"author": "Отдел продаж", "description": "Перевыпуск токена"})).json()
    first = (await client.post(f"/api/requests/{req['id']}/token", headers=support)).json()
    second = (await client.post(f"/api/requests/{req['id']}/token", headers=support)).json()
    tokens = {t["id"]: t for t in (await client.get("/api/tokens", headers=admin)).json()}
    assert tokens[first["id"]]["status"] == "revoked"
    assert tokens[second["id"]]["status"] == "issued"
    # отозванный токен нельзя направить администратору, новый — можно активировать
    assert (await client.post(f"/api/tokens/{first['id']}/send", headers=support)).status_code == 409
    assert (await client.post(f"/api/tokens/{second['id']}/send", headers=support)).status_code == 200
    assert (await client.post(f"/api/tokens/{second['id']}/receive", headers=admin)).status_code == 200
    assert (await client.get("/api/public/hosts", headers={"X-API-Token": second["token"]})).status_code == 200


async def test_close_request_revokes_pending_token(client, support, admin):
    req = (await client.post("/api/requests", headers=support,
                             json={"author": "Склад", "description": "Закрытие заявки с токеном"})).json()
    token = (await client.post(f"/api/requests/{req['id']}/token", headers=support)).json()
    assert (await client.post(f"/api/requests/{req['id']}/status", json={"status": "closed"}, headers=support)).status_code == 200
    tokens = {t["id"]: t for t in (await client.get("/api/tokens", headers=admin)).json()}
    assert tokens[token["id"]]["status"] == "revoked"
    assert (await client.post(f"/api/tokens/{token['id']}/send", headers=support)).status_code == 409
    assert (await client.post(f"/api/tokens/{token['id']}/receive", headers=admin)).status_code == 409
