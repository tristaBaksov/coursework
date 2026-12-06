import time
import uuid

import jwt
from asyncpg import Connection

from app.core.config import get_settings
from app.core.errors import AppError, Forbidden
from app.core.security import (create_access_token, create_refresh_token, decode_token,
                               hash_password, verify_password)
from app.repositories import users_repo
from app.services import audit_service

# Простая защита от перебора паролей: счётчик неудачных попыток по логину
_failures: dict[str, tuple[int, float]] = {}
DUMMY_HASH = hash_password("dummy-password-for-timing")


def _check_lock(login: str) -> None:
    settings = get_settings()
    count, since = _failures.get(login.lower(), (0, 0.0))
    if count >= settings.login_max_failures and time.monotonic() - since < settings.login_lock_seconds:
        raise AppError("Слишком много неудачных попыток входа. Повторите через минуту.", 429)


def _register_failure(login: str) -> None:
    key = login.lower()
    count, since = _failures.get(key, (0, time.monotonic()))
    if time.monotonic() - since > get_settings().login_lock_seconds:
        count, since = 0, time.monotonic()
    _failures[key] = (count + 1, since)


async def _issue_pair(conn: Connection, user_id: int, role: str) -> dict:
    refresh, jti, expires = create_refresh_token(user_id)
    await users_repo.save_refresh_session(conn, jti, user_id, expires)
    return {
        "access_token": create_access_token(user_id, role),
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": get_settings().access_token_minutes * 60,
    }


async def login(conn: Connection, username: str, password: str, ip: str | None) -> dict:
    _check_lock(username)
    user = await users_repo.get_by_login(conn, username)
    password_ok = verify_password(password, user["password_hash"] if user else DUMMY_HASH)
    if user is None or not password_ok:
        _register_failure(username)
        await audit_service.log(conn, None, "login_failed", "auth", None, {"login": username}, ip)
        raise AppError("Неверный логин или пароль", 401)
    if user["is_blocked"]:
        await audit_service.log(conn, user["id"], "login_blocked", "auth", user["id"], None, ip)
        raise Forbidden("Учётная запись заблокирована. Обратитесь к администратору.")
    _failures.pop(username.lower(), None)
    async with conn.transaction():
        tokens = await _issue_pair(conn, user["id"], user["role"])
        await audit_service.log(conn, user["id"], "login", "auth", user["id"], None, ip)
    return tokens


async def register(conn: Connection, data: dict, ip: str | None) -> dict:
    """Самостоятельная регистрация всегда создаёт пользователя с минимальной ролью (поддержка)."""
    async with conn.transaction():
        user_id = await users_repo.insert_user(conn, data["login"], data["email"],
                                               hash_password(data["password"]), data["full_name"], "support")
        await audit_service.log(conn, user_id, "register", "user", user_id, {"login": data["login"]}, ip)
        return await _issue_pair(conn, user_id, "support")


async def refresh(conn: Connection, refresh_token: str) -> dict:
    try:
        payload = decode_token(refresh_token, "refresh")
    except jwt.PyJWTError:
        raise AppError("Недействительный refresh-токен", 401)
    async with conn.transaction():
        if not await users_repo.revoke_refresh_session(conn, uuid.UUID(payload["jti"])):
            raise AppError("Сессия завершена, войдите снова", 401)
        user = await users_repo.get_by_id(conn, int(payload["sub"]))
        if user is None or user["is_blocked"]:
            raise AppError("Учётная запись недоступна", 401)
        return await _issue_pair(conn, user["id"], user["role"])


async def logout(conn: Connection, refresh_token: str | None, user_id: int, ip: str | None) -> None:
    if refresh_token:
        try:
            payload = decode_token(refresh_token, "refresh")
            await users_repo.revoke_refresh_session(conn, uuid.UUID(payload["jti"]))
        except jwt.PyJWTError:
            pass
    await audit_service.log(conn, user_id, "logout", "auth", user_id, None, ip)


async def change_password(conn: Connection, user_id: int, old: str, new: str, ip: str | None) -> None:
    user = await users_repo.get_by_id(conn, user_id)
    if user is None or not verify_password(old, user["password_hash"]):
        raise AppError("Текущий пароль указан неверно", 400)
    async with conn.transaction():
        await users_repo.set_password(conn, user_id, hash_password(new))
        await users_repo.revoke_all_sessions(conn, user_id)
        await audit_service.log(conn, user_id, "change_password", "user", user_id, None, ip)


async def profile(conn: Connection, user) -> dict:
    return {
        "id": user.id, "login": user.login, "email": user.email, "full_name": user.full_name,
        "role": user.role, "role_title": user.role_title,
        "project_ids": await users_repo.user_project_ids(conn, user.id),
    }
