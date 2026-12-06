"""Зависимости FastAPI: текущий пользователь и проверка ролей на сервере."""
from collections.abc import AsyncIterator
from dataclasses import dataclass

import asyncpg
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_token
from app.db.pool import get_pool
from app.repositories import users_repo

bearer = HTTPBearer(auto_error=False)

ADMIN, DEVOPS, SUPPORT = "admin", "devops", "support"


@dataclass(frozen=True)
class CurrentUser:
    id: int
    login: str
    email: str
    full_name: str
    role: str
    role_title: str

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN


async def get_conn() -> AsyncIterator[asyncpg.Connection]:
    async with get_pool().acquire() as conn:
        yield conn


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    conn: asyncpg.Connection = Depends(get_conn),
) -> CurrentUser:
    if creds is None or creds.scheme.lower() != "bearer":
        raise _unauthorized("Требуется аутентификация")
    try:
        payload = decode_token(creds.credentials, "access")
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Срок действия токена истёк, войдите снова")
    except jwt.PyJWTError:
        raise _unauthorized("Недействительный токен")
    row = await users_repo.get_by_id(conn, int(payload["sub"]))
    if row is None:
        raise _unauthorized("Пользователь не найден")
    if row["is_blocked"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Учётная запись заблокирована")
    return CurrentUser(row["id"], row["login"], row["email"], row["full_name"], row["role"], row["role_title"])


def require_roles(*roles: str):
    async def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Недостаточно прав для выполнения операции")
        return user

    return checker


def client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None
