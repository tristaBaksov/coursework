from asyncpg import Connection
from fastapi import APIRouter, Depends, Request

from app.core.deps import ADMIN, DEVOPS, CurrentUser, client_ip, get_conn, require_roles
from app.schemas.common import Message
from app.schemas.users import PasswordReset, RoleOut, UserCreate, UserOut, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/api/users", tags=["Пользователи"])
admin_only = require_roles(ADMIN)


@router.get("", response_model=list[UserOut])
async def list_users(_: CurrentUser = Depends(require_roles(ADMIN, DEVOPS)), conn: Connection = Depends(get_conn)):
    # DevOps видит список для выбора ответственного за хост
    return await user_service.list_users(conn)


@router.get("/roles", response_model=list[RoleOut])
async def roles(_: CurrentUser = Depends(admin_only), conn: Connection = Depends(get_conn)):
    return await user_service.list_roles(conn)


@router.post("", response_model=UserOut, status_code=201)
async def create_user(body: UserCreate, request: Request, user: CurrentUser = Depends(admin_only),
                      conn: Connection = Depends(get_conn)):
    return await user_service.create_user(conn, body.model_dump(), user.id, client_ip(request))


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: int, body: UserUpdate, request: Request, user: CurrentUser = Depends(admin_only),
                      conn: Connection = Depends(get_conn)):
    return await user_service.update_user(conn, user_id, body.model_dump(), user.id, client_ip(request))


@router.post("/{user_id}/password", response_model=Message)
async def reset_password(user_id: int, body: PasswordReset, request: Request,
                         user: CurrentUser = Depends(admin_only), conn: Connection = Depends(get_conn)):
    await user_service.reset_password(conn, user_id, body.new_password, user.id, client_ip(request))
    return {"detail": "Пароль пользователя изменён"}


@router.delete("/{user_id}", response_model=Message)
async def delete_user(user_id: int, request: Request, user: CurrentUser = Depends(admin_only),
                      conn: Connection = Depends(get_conn)):
    await user_service.delete_user(conn, user_id, user.id, client_ip(request))
    return {"detail": "Пользователь удалён"}
