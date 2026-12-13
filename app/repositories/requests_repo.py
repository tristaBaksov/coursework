"""SQL-запросы для заявок пользователей и API-токенов."""
from asyncpg import Connection, Record

REQUEST_COLUMNS = """r.id, r.author, r.contact_email, r.description, r.status, r.accepted_by,
                     u.full_name AS accepted_by_name, r.created_at"""

TOKEN_LIST_SQL = """
SELECT t.id, t.request_id, ar.author AS request_author, t.token_prefix, t.status,
       t.created_by, cu.full_name AS created_by_name, t.received_by, ru.full_name AS received_by_name,
       t.created_at, t.sent_at, t.expires_at
  FROM api_tokens t
  LEFT JOIN access_requests ar ON ar.id = t.request_id
  LEFT JOIN users cu ON cu.id = t.created_by
  LEFT JOIN users ru ON ru.id = t.received_by
 WHERE ($1::text IS NULL OR t.status = $1)
 ORDER BY t.created_at DESC"""


async def insert_request(conn: Connection, author: str, contact_email: str | None,
                         description: str, accepted_by: int) -> int:
    return await conn.fetchval(
        """INSERT INTO access_requests (author, contact_email, description, accepted_by)
           VALUES ($1, $2, $3, $4) RETURNING id""",
        author, contact_email, description, accepted_by,
    )


async def list_requests(conn: Connection, status: str | None) -> list[Record]:
    return await conn.fetch(
        f"""SELECT {REQUEST_COLUMNS} FROM access_requests r LEFT JOIN users u ON u.id = r.accepted_by
             WHERE ($1::text IS NULL OR r.status = $1) ORDER BY r.created_at DESC""",
        status,
    )


async def get_request(conn: Connection, request_id: int) -> Record | None:
    return await conn.fetchrow(
        f"SELECT {REQUEST_COLUMNS} FROM access_requests r LEFT JOIN users u ON u.id = r.accepted_by WHERE r.id = $1",
        request_id,
    )


async def set_request_status(conn: Connection, request_id: int, status: str) -> None:
    await conn.execute("UPDATE access_requests SET status = $2 WHERE id = $1", request_id, status)


async def insert_token(conn: Connection, request_id: int, created_by: int, token_hash: str, prefix: str) -> int:
    return await conn.fetchval(
        """INSERT INTO api_tokens (request_id, created_by, token_hash, token_prefix)
           VALUES ($1, $2, $3, $4) RETURNING id""",
        request_id, created_by, token_hash, prefix,
    )


async def get_token(conn: Connection, token_id: int) -> Record | None:
    return await conn.fetchrow("SELECT * FROM api_tokens WHERE id = $1", token_id)


async def revoke_pending_tokens(conn: Connection, request_id: int) -> int:
    """Отзывает ещё не активированные токены заявки (перевыпуск или закрытие заявки)."""
    result = await conn.execute(
        "UPDATE api_tokens SET status = 'revoked' WHERE request_id = $1 AND status IN ('issued', 'sent_to_admin')",
        request_id,
    )
    return int(result.split()[-1])


async def list_tokens(conn: Connection, status: str | None) -> list[Record]:
    return await conn.fetch(TOKEN_LIST_SQL, status)


async def update_token_status(conn: Connection, token_id: int, new_status: str, allowed_from: list[str],
                              actor_id: int | None = None) -> bool:
    result = await conn.execute(
        """UPDATE api_tokens
              SET status = $2::varchar,
                  sent_at = CASE WHEN $2::varchar = 'sent_to_admin' THEN now() ELSE sent_at END,
                  received_by = CASE WHEN $2::varchar = 'active' THEN $4 ELSE received_by END
            WHERE id = $1 AND status = ANY($3::text[])""",
        token_id, new_status, allowed_from, actor_id,
    )
    return result == "UPDATE 1"


async def delete_token(conn: Connection, token_id: int) -> bool:
    result = await conn.execute("DELETE FROM api_tokens WHERE id = $1", token_id)
    return result == "DELETE 1"


async def find_active_token(conn: Connection, token_hash: str) -> Record | None:
    return await conn.fetchrow(
        "SELECT id, request_id FROM api_tokens WHERE token_hash = $1 AND status = 'active' AND expires_at > now()",
        token_hash,
    )
