"""Заявки, токены, журнал действий, внешний API по токену."""
from typing import Literal

from asyncpg import Connection
from fastapi import APIRouter, Depends, Header, Query, Request

from app.core.deps import ADMIN, SUPPORT, CurrentUser, client_ip, get_conn, require_roles
from app.repositories import hosts_repo
from app.schemas.common import IssuedToken, Message, RequestCreate, RequestStatusIn
from app.services import audit_service, request_service
from app.services.common import page

router = APIRouter(prefix="/api", tags=["Заявки и токены"])
support_or_admin = require_roles(SUPPORT, ADMIN)
admin_only = require_roles(ADMIN)


@router.get("/requests")
async def list_requests(status: str | None = Query(None, max_length=20), _: CurrentUser = Depends(support_or_admin),
                        conn: Connection = Depends(get_conn)):
    return await request_service.list_requests(conn, status)


@router.post("/requests", status_code=201)
async def create_request(body: RequestCreate, request: Request, user: CurrentUser = Depends(support_or_admin),
                         conn: Connection = Depends(get_conn)):
    return await request_service.create_request(conn, user, body.model_dump(), client_ip(request))


@router.post("/requests/{request_id}/status")
async def set_request_status(request_id: int, body: RequestStatusIn, request: Request,
                             user: CurrentUser = Depends(support_or_admin), conn: Connection = Depends(get_conn)):
    return await request_service.set_request_status(conn, user, request_id, body.status, client_ip(request))


@router.post("/requests/{request_id}/token", response_model=IssuedToken, status_code=201)
async def issue_token(request_id: int, request: Request, user: CurrentUser = Depends(support_or_admin),
                      conn: Connection = Depends(get_conn)):
    return await request_service.issue_token(conn, user, request_id, client_ip(request))


@router.get("/tokens")
async def list_tokens(status: str | None = Query(None, max_length=20), _: CurrentUser = Depends(support_or_admin),
                      conn: Connection = Depends(get_conn)):
    return await request_service.list_tokens(conn, status)


@router.post("/tokens/{token_id}/send")
async def send_token(token_id: int, request: Request, user: CurrentUser = Depends(support_or_admin),
                     conn: Connection = Depends(get_conn)):
    return await request_service.send_to_admin(conn, user, token_id, client_ip(request))


@router.post("/tokens/{token_id}/{action}", response_model=Message)
async def change_token(token_id: int, action: Literal["receive", "revoke"], request: Request,
                       user: CurrentUser = Depends(admin_only), conn: Connection = Depends(get_conn)):
    await request_service.change_token(conn, user, token_id, action, client_ip(request))
    return {"detail": "Токен активирован" if action == "receive" else "Токен отозван"}


@router.delete("/tokens/{token_id}", response_model=Message)
async def delete_token(token_id: int, request: Request, user: CurrentUser = Depends(admin_only),
                       conn: Connection = Depends(get_conn)):
    await request_service.delete_token(conn, user, token_id, client_ip(request))
    return {"detail": "Токен удалён"}


@router.get("/audit")
async def audit_log(entity: str | None = Query(None, max_length=50), user_id: int | None = None,
                    action: str | None = Query(None, max_length=50), limit: int = Query(100, ge=1, le=1000),
                    offset: int = Query(0, ge=0), _: CurrentUser = Depends(admin_only),
                    conn: Connection = Depends(get_conn)):
    return await audit_service.list_entries(conn, entity, user_id, action, limit, offset)


@router.get("/public/hosts", tags=["Внешний API"])
async def public_hosts(x_api_token: str | None = Header(None), conn: Connection = Depends(get_conn)):
    """Только чтение: список хостов и статусов по активному API-токену."""
    await request_service.resolve_api_token(conn, x_api_token)
    rows = await hosts_repo.list_hosts(conn, 0, True, None, None, None, None, "name", "asc", 1000, 0)
    keep = ("id", "name", "ip_address", "status", "project_name", "environment_name", "last_check_at")
    return [{k: v for k, v in item.items() if k in keep} for item in page(rows)["items"]]
