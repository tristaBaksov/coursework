import logging

import asyncpg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 400

    def __init__(self, detail: str, status_code: int | None = None):
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code


class NotFound(AppError):
    status_code = 404


class Forbidden(AppError):
    status_code = 403


class Conflict(AppError):
    status_code = 409


CONSTRAINT_MESSAGES = {
    "users_login_key": "Пользователь с таким логином уже существует",
    "users_login_lower_idx": "Пользователь с таким логином уже существует",
    "users_email_key": "Пользователь с таким email уже существует",
    "projects_name_key": "Проект с таким названием уже существует",
    "hosts_project_name_key": "В проекте уже есть хост с таким именем",
    "incidents_one_open_per_host": "По этому хосту уже есть открытый инцидент",
    "hc_timeout_lt_interval": "Таймаут должен быть меньше интервала проверки",
    "hc_tcp_needs_port": "Для TCP-проверки необходимо указать порт",
    "hosts_project_id_fkey": "Нельзя удалить проект, в котором есть хосты",
    "users_role_id_fkey": "Роль используется пользователями",
}

FIELD_NAMES = {
    "login": "Логин", "email": "Email", "password": "Пароль", "full_name": "ФИО", "name": "Название",
    "ip_address": "IP-адрес", "cpu": "CPU", "ram_gb": "RAM", "storage_gb": "Накопитель",
    "interval_seconds": "Интервал", "timeout_seconds": "Таймаут", "port": "Порт", "http_url": "URL",
    "description": "Описание", "author": "Автор",
}


def _validation_message(exc: RequestValidationError, lang: str = "ru") -> str:
    from app.core.i18n import FIELD_NAMES_EN, tr
    names = FIELD_NAMES_EN if lang == "en" else FIELD_NAMES
    parts = []
    for err in exc.errors()[:5]:
        loc = [str(x) for x in err.get("loc", []) if x not in ("body", "query", "path")]
        field = names.get(loc[-1], loc[-1]) if loc else tr("Запрос", lang)
        msg = tr(err.get("msg", "").removeprefix("Value error, "), lang)
        parts.append(f"{field}: {msg}")
    return "; ".join(parts) or tr("Некорректные данные запроса", lang)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        from app.core.i18n import negotiate_lang
        lang = negotiate_lang(request.headers.get("accept-language"))
        return JSONResponse({"detail": _validation_message(exc, lang)}, status_code=422)

    @app.exception_handler(asyncpg.UniqueViolationError)
    async def unique_error(_: Request, exc: asyncpg.UniqueViolationError):
        msg = CONSTRAINT_MESSAGES.get(exc.constraint_name, "Запись с такими данными уже существует")
        return JSONResponse({"detail": msg}, status_code=409)

    @app.exception_handler(asyncpg.ForeignKeyViolationError)
    async def fk_error(_: Request, exc: asyncpg.ForeignKeyViolationError):
        msg = CONSTRAINT_MESSAGES.get(exc.constraint_name, "Связанная запись не найдена или используется")
        return JSONResponse({"detail": msg}, status_code=409)

    @app.exception_handler(asyncpg.CheckViolationError)
    async def check_error(_: Request, exc: asyncpg.CheckViolationError):
        msg = CONSTRAINT_MESSAGES.get(exc.constraint_name, "Значение не прошло проверку базы данных")
        return JSONResponse({"detail": msg}, status_code=422)

    @app.exception_handler(asyncpg.DataError)
    async def data_error(_: Request, exc: asyncpg.DataError):
        return JSONResponse({"detail": "Некорректный формат данных"}, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.exception("Необработанная ошибка при %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "Внутренняя ошибка сервера. Попробуйте позже."}, status_code=500)


__all__ = ["AppError", "NotFound", "Forbidden", "Conflict", "HTTPException", "register_error_handlers"]
