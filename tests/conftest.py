"""Тесты работают с отдельной БД (TEST_DATABASE_URL), которая заполняется тестовыми данными."""
import os

TEST_DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/hostmonitor_test")
os.environ["DATABASE_URL"] = TEST_DSN
os.environ["HEALTHCHECK_ENABLED"] = "false"
os.environ["EMAIL_LOG_FILE"] = "logs/test_emails.log"
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-123456")

import httpx  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402

from app.db import pool as db_pool  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import USERS, seed  # noqa: E402

PASSWORDS = {login: password for login, _, _, _, password in USERS}


@pytest_asyncio.fixture(scope="session", autouse=True)
async def database():
    await seed(TEST_DSN, "--force")
    pool = await db_pool.init_pool(TEST_DSN)
    yield pool
    await db_pool.close_pool()


@pytest_asyncio.fixture(scope="session")
async def client(database):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _token(client: httpx.AsyncClient, login: str) -> dict:
    r = await client.post("/login", json={"username": login, "password": PASSWORDS[login]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest_asyncio.fixture(scope="session")
async def admin(client):
    return await _token(client, "admin")


@pytest_asyncio.fixture(scope="session")
async def devops1(client):
    return await _token(client, "devops1")


@pytest_asyncio.fixture(scope="session")
async def support(client):
    return await _token(client, "support1")


@pytest.fixture
def pool(database):
    return database


async def host_id_by_name(client, headers, name: str) -> int:
    r = await client.get("/api/hosts", params={"search": name}, headers=headers)
    return next(h["id"] for h in r.json()["items"] if h["name"] == name)
