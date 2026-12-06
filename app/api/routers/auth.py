from asyncpg import Connection
from fastapi import APIRouter, Depends, Request

from app.core.deps import CurrentUser, client_ip, get_conn, get_current_user
from app.schemas.auth import ChangePasswordIn, LoginIn, ProfileOut, RefreshIn, RegisterIn, TokenPair
from app.schemas.common import Message
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Аутентификация"])
# Пути из диаграммы последовательности записки: POST /login и GET /profile
root_router = APIRouter(tags=["Аутентификация"])


@router.post("/login", response_model=TokenPair)
@root_router.post("/login", response_model=TokenPair)
async def login(body: LoginIn, request: Request, conn: Connection = Depends(get_conn)):
    return await auth_service.login(conn, body.username, body.password, client_ip(request))


@router.get("/profile", response_model=ProfileOut)
@root_router.get("/profile", response_model=ProfileOut)
async def profile(user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await auth_service.profile(conn, user)


@router.post("/register", response_model=TokenPair, status_code=201)
async def register(body: RegisterIn, request: Request, conn: Connection = Depends(get_conn)):
    return await auth_service.register(conn, body.model_dump(), client_ip(request))


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshIn, conn: Connection = Depends(get_conn)):
    return await auth_service.refresh(conn, body.refresh_token)


@router.post("/logout", response_model=Message)
async def logout(request: Request, body: RefreshIn | None = None,
                 user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    await auth_service.logout(conn, body.refresh_token if body else None, user.id, client_ip(request))
    return {"detail": "Вы вышли из системы"}


@router.post("/change-password", response_model=Message)
async def change_password(body: ChangePasswordIn, request: Request,
                          user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    await auth_service.change_password(conn, user.id, body.old_password, body.new_password, client_ip(request))
    return {"detail": "Пароль изменён. Войдите снова на других устройствах."}
