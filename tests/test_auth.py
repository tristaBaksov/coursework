from tests.conftest import PASSWORDS


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


async def test_login_and_profile(client):
    r = await client.post("/login", json={"username": "admin", "password": PASSWORDS["admin"]})
    assert r.status_code == 200
    tokens = r.json()
    assert tokens["access_token"] and tokens["refresh_token"]
    r = await client.get("/profile", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert r.status_code == 200
    assert r.json()["role"] == "admin"


async def test_wrong_password(client):
    r = await client.post("/login", json={"username": "devops2", "password": "wrong-pass-1"})
    assert r.status_code == 401
    assert "Неверный" in r.json()["detail"]


async def test_profile_rejects_invalid_token(client):
    assert (await client.get("/profile")).status_code == 401
    r = await client.get("/profile", headers={"Authorization": "Bearer invalid.token.value"})
    assert r.status_code == 401


async def test_refresh_rotation(client):
    pair = (await client.post("/api/auth/login", json={"username": "devops2", "password": PASSWORDS["devops2"]})).json()
    r = await client.post("/api/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert r.status_code == 200
    # повторное использование старого refresh-токена запрещено
    r = await client.post("/api/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert r.status_code == 401


async def test_register_gets_minimal_role(client):
    body = {"login": "newcomer", "email": "newcomer@example.com", "full_name": "Новый Сотрудник", "password": "Passw0rd1"}
    r = await client.post("/api/auth/register", json=body)
    assert r.status_code == 201
    profile = (await client.get("/profile", headers={"Authorization": f"Bearer {r.json()['access_token']}"})).json()
    assert profile["role"] == "support"
    dup = await client.post("/api/auth/register", json=body)
    assert dup.status_code == 409


async def test_register_validation(client):
    r = await client.post("/api/auth/register", json={"login": "x", "email": "bad", "full_name": "A", "password": "123"})
    assert r.status_code == 422


async def test_blocked_user_cannot_login(client, admin):
    users = (await client.get("/api/users", headers=admin)).json()
    target = next(u for u in users if u["login"] == "newcomer")
    login = await client.post("/login", json={"username": "newcomer", "password": "Passw0rd1"})
    token = {"Authorization": f"Bearer {login.json()['access_token']}"}
    r = await client.patch(f"/api/users/{target['id']}", json={"is_blocked": True}, headers=admin)
    assert r.status_code == 200 and r.json()["is_blocked"] is True
    assert (await client.post("/login", json={"username": "newcomer", "password": "Passw0rd1"})).status_code == 403
    # уже выданный access-токен перестаёт работать сразу
    assert (await client.get("/profile", headers=token)).status_code == 403


async def test_change_password(client):
    pair = (await client.post("/login", json={"username": "devops2", "password": PASSWORDS["devops2"]})).json()
    headers = {"Authorization": f"Bearer {pair['access_token']}"}
    r = await client.post("/api/auth/change-password", headers=headers,
                          json={"old_password": PASSWORDS["devops2"], "new_password": "NewPassw0rd"})
    assert r.status_code == 200
    assert (await client.post("/login", json={"username": "devops2", "password": "NewPassw0rd"})).status_code == 200
    await client.post("/api/auth/change-password", headers=headers,
                      json={"old_password": "NewPassw0rd", "new_password": PASSWORDS["devops2"]})
