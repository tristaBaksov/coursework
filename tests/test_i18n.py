"""Локализация сообщений API по Accept-Language (ru по умолчанию, en по запросу)."""

EN = {"Accept-Language": "en"}


async def test_login_error_english(client):
    r = await client.post("/login", json={"username": "nosuchuser", "password": "Wrong123!"}, headers=EN)
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect login or password"


async def test_login_error_russian_default(client):
    r = await client.post("/login", json={"username": "nosuchuser", "password": "Wrong123!"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Неверный логин или пароль"


async def test_validation_english(client, admin):
    r = await client.post("/api/projects", json={"name": "  "}, headers=admin | EN)
    assert r.status_code == 422
    assert r.json()["detail"].startswith("Name:")


async def test_validation_russian_default(client, admin):
    r = await client.post("/api/projects", json={"name": "  "}, headers=admin)
    assert r.status_code == 422
    assert r.json()["detail"].startswith("Название:")


async def test_forbidden_english(client, support):
    r = await client.get("/api/audit", headers=support | EN)
    assert r.status_code == 403
    assert r.json()["detail"] == "Insufficient permissions for this operation"


async def test_not_found_english(client, admin):
    r = await client.get("/api/hosts/999999", headers=admin | EN)
    assert r.status_code == 404
    assert r.json()["detail"] == "Host not found"


async def test_success_detail_english(client, admin):
    r = await client.post("/api/auth/logout", headers=admin | EN)
    assert r.status_code == 200
    assert r.json()["detail"] == "You have signed out"


async def test_request_transition_english(client, support):
    req = (await client.post("/api/requests", headers=support,
                             json={"author": "Локализация", "description": "Проверка перевода"})).json()
    await client.post(f"/api/requests/{req['id']}/status", json={"status": "closed"}, headers=support)
    r = await client.post(f"/api/requests/{req['id']}/status", json={"status": "rejected"}, headers=support | EN)
    assert r.status_code == 409
    assert r.json()["detail"] == "A request in status “closed” cannot be moved to “rejected”"