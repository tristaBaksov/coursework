import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


def _encode(payload: dict, lifetime: timedelta) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {**payload, "iat": now, "exp": now + lifetime}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int, role: str) -> str:
    minutes = get_settings().access_token_minutes
    return _encode({"sub": str(user_id), "role": role, "type": "access"}, timedelta(minutes=minutes))


def create_refresh_token(user_id: int) -> tuple[str, uuid.UUID, datetime]:
    days = get_settings().refresh_token_days
    jti = uuid.uuid4()
    expires = datetime.now(timezone.utc) + timedelta(days=days)
    token = _encode({"sub": str(user_id), "type": "refresh", "jti": str(jti)}, timedelta(days=days))
    return token, jti, expires


def decode_token(token: str, expected_type: str) -> dict:
    """Проверяет подпись и срок действия; бросает jwt.PyJWTError при ошибке."""
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Неверный тип токена")
    return payload


def generate_api_token() -> tuple[str, str, str]:
    """Возвращает (токен в открытом виде, sha256-хеш, префикс для отображения)."""
    token = "hm_" + secrets.token_urlsafe(32)
    return token, hash_api_token(token), token[:10]


def hash_api_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
