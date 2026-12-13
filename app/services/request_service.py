"""Заявки пользователей и токены: поддержка принимает заявку, выпускает токен и передаёт администратору."""
from asyncpg import Connection

from app.core.deps import CurrentUser
from app.core.errors import AppError, Conflict, NotFound
from app.core.security import generate_api_token, hash_api_token
from app.repositories import notifications_repo, requests_repo
from app.services import audit_service, notification_service
from app.services.common import row_dict, rows_list

# Ручные переводы статуса заявки; closed и rejected — терминальные (переходов из них нет)
REQUEST_TRANSITIONS = {
    "new": {"closed", "rejected"},
    "token_issued": {"closed"},
    "sent_to_admin": {"closed"},
}


async def create_request(conn: Connection, user: CurrentUser, data: dict, ip: str | None) -> dict:
    async with conn.transaction():
        request_id = await requests_repo.insert_request(conn, data["author"], data.get("contact_email"),
                                                        data["description"], user.id)
        await audit_service.log(conn, user.id, "create", "request", request_id, {"author": data["author"]}, ip)
    return row_dict(await requests_repo.get_request(conn, request_id))


async def list_requests(conn: Connection, status: str | None) -> list[dict]:
    return rows_list(await requests_repo.list_requests(conn, status))


async def set_request_status(conn: Connection, user: CurrentUser, request_id: int, status: str,
                             ip: str | None) -> dict:
    request = await requests_repo.get_request(conn, request_id)
    if request is None:
        raise NotFound("Заявка не найдена")
    if status not in REQUEST_TRANSITIONS.get(request["status"], set()):
        raise Conflict(f"Заявку в статусе «{request['status']}» нельзя перевести в «{status}»")
    async with conn.transaction():
        await requests_repo.set_request_status(conn, request_id, status)
        revoked = await requests_repo.revoke_pending_tokens(conn, request_id)
        await audit_service.log(conn, user.id, "set_status", "request", request_id,
                                {"status": status, "revoked_tokens": revoked}, ip)
    return row_dict(await requests_repo.get_request(conn, request_id))


async def issue_token(conn: Connection, user: CurrentUser, request_id: int, ip: str | None) -> dict:
    request = await requests_repo.get_request(conn, request_id)
    if request is None:
        raise NotFound("Заявка не найдена")
    if request["status"] not in ("new", "token_issued"):
        raise Conflict("По заявке в этом статусе нельзя сформировать токен")
    token, token_hash, prefix = generate_api_token()
    async with conn.transaction():
        # перевыпуск отзывает прежний токен заявки: действующим остаётся только последний
        revoked = await requests_repo.revoke_pending_tokens(conn, request_id)
        token_id = await requests_repo.insert_token(conn, request_id, user.id, token_hash, prefix)
        await requests_repo.set_request_status(conn, request_id, "token_issued")
        await audit_service.log(conn, user.id, "issue", "token", token_id,
                                {"request_id": request_id, "revoked_tokens": revoked}, ip)
    saved = await requests_repo.get_token(conn, token_id)
    return {"id": token_id, "token": token, "token_prefix": prefix, "expires_at": saved["expires_at"]}


async def send_to_admin(conn: Connection, user: CurrentUser, token_id: int, ip: str | None) -> dict:
    token = await requests_repo.get_token(conn, token_id)
    if token is None:
        raise NotFound("Токен не найден")
    message = f"Специалист поддержки {user.full_name} направил токен {token['token_prefix']}… по заявке #{token['request_id']}"
    async with conn.transaction():
        if not await requests_repo.update_token_status(conn, token_id, "sent_to_admin", ["issued"]):
            raise Conflict("Токен уже передан или отозван")
        if token["request_id"]:
            await requests_repo.set_request_status(conn, token["request_id"], "sent_to_admin")
        recipients = await notifications_repo.create_for_admins(conn, message)
        await audit_service.log(conn, user.id, "send_to_admin", "token", token_id, None, ip)
    notification_service.schedule_email([r["email"] for r in recipients], "info", message)
    saved = row_dict(await requests_repo.get_token(conn, token_id))
    saved.pop("token_hash", None)
    return saved


async def list_tokens(conn: Connection, status: str | None) -> list[dict]:
    return rows_list(await requests_repo.list_tokens(conn, status))


async def change_token(conn: Connection, user: CurrentUser, token_id: int, action: str, ip: str | None) -> None:
    """Администратор получает (активирует) или отзывает токен."""
    transitions = {"receive": ("active", ["sent_to_admin"]), "revoke": ("revoked", ["issued", "sent_to_admin", "active"])}
    new_status, allowed = transitions[action]
    async with conn.transaction():
        if not await requests_repo.update_token_status(conn, token_id, new_status, allowed, user.id):
            raise Conflict("Операция недоступна для текущего статуса токена")
        await audit_service.log(conn, user.id, action, "token", token_id, None, ip)


async def delete_token(conn: Connection, user: CurrentUser, token_id: int, ip: str | None) -> None:
    async with conn.transaction():
        if not await requests_repo.delete_token(conn, token_id):
            raise NotFound("Токен не найден")
        await audit_service.log(conn, user.id, "delete", "token", token_id, None, ip)


async def resolve_api_token(conn: Connection, token: str | None) -> int:
    if not token:
        raise AppError("Требуется заголовок X-API-Token", 401)
    row = await requests_repo.find_active_token(conn, hash_api_token(token))
    if row is None:
        raise AppError("Токен недействителен, не активирован администратором или отозван", 401)
    return row["id"]
