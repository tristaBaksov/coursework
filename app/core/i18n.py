"""Локализация сообщений API (RU/EN) по заголовку Accept-Language.

Канонический язык сообщений — русский; английские тексты берутся из каталога.
Перевод применяется к строке detail JSON-ответов на границе приложения (middleware),
данные (имена хостов, проектов, тексты инцидентов и писем) не переводятся.
"""
import json
import re

from starlette.responses import JSONResponse, Response

EN_MESSAGES = {
    # аутентификация и доступ
    "Требуется аутентификация": "Authentication required",
    "Срок действия токена истёк, войдите снова": "The token has expired, sign in again",
    "Недействительный токен": "Invalid token",
    "Пользователь не найден": "User not found",
    "Учётная запись заблокирована": "The account is blocked",
    "Недостаточно прав для выполнения операции": "Insufficient permissions for this operation",
    "Нет доступа к проекту": "No access to the project",
    "Изменять инфраструктуру можно только в назначенных вам проектах": "You can modify infrastructure only in your assigned projects",
    "Слишком много неудачных попыток входа. Повторите через минуту.": "Too many failed sign-in attempts. Try again in a minute.",
    "Неверный логин или пароль": "Incorrect login or password",
    "Учётная запись заблокирована. Обратитесь к администратору.": "The account is blocked. Contact the administrator.",
    "Недействительный refresh-токен": "Invalid refresh token",
    "Сессия завершена, войдите снова": "The session has ended, sign in again",
    "Учётная запись недоступна": "The account is unavailable",
    "Текущий пароль указан неверно": "The current password is incorrect",
    # хосты и проекты
    "Хост не найден": "Host not found",
    "Часть хостов не найдена": "Some of the hosts were not found",
    "Файл больше 2 МБ": "The file exceeds 2 MB",
    "Окружение не найдено": "Environment not found",
    "Проект не найден": "Project not found",
    "Ответственный пользователь не найден или заблокирован": "The responsible user was not found or is blocked",
    "Ответственный должен иметь доступ к проекту хоста": "The responsible user must have access to the host's project",
    "Пользователи в списке повторяются": "The user list contains duplicates",
    # инциденты
    "Инцидент не найден": "Incident not found",
    "По этому хосту уже есть открытый инцидент": "This host already has an open incident",
    "Инцидент уже закрыт": "The incident is already closed",
    "У хоста не назначен ответственный; выберите получателя": "The host has no responsible user; choose a recipient",
    "Получатель не найден": "Recipient not found",
    # заявки и токены
    "Заявка не найдена": "Request not found",
    "По заявке в этом статусе нельзя сформировать токен": "A token cannot be issued for a request in this status",
    "Токен не найден": "Token not found",
    "Токен уже передан или отозван": "The token has already been sent or revoked",
    "Операция недоступна для текущего статуса токена": "The operation is not allowed for the current token status",
    "Требуется заголовок X-API-Token": "The X-API-Token header is required",
    "Токен недействителен, не активирован администратором или отозван": "The token is invalid, not activated by the administrator, or revoked",
    # отчёты и импорт
    "Начало периода должно быть раньше конца": "The period start must be earlier than the end",
    "Период отчёта не может превышать один год": "The report period cannot exceed one year",
    "Не удалось определить кодировку файла (ожидается UTF-8 или Windows-1251)": "Could not detect the file encoding (expected UTF-8 or Windows-1251)",
    # пользователи
    "Нельзя лишить прав или заблокировать последнего администратора": "Cannot demote or block the last administrator",
    "Нельзя удалить собственную учётную запись": "Cannot delete your own account",
    # обработчики ошибок БД и валидации
    "Запись с такими данными уже существует": "A record with such data already exists",
    "Связанная запись не найдена или используется": "The related record was not found or is in use",
    "Значение не прошло проверку базы данных": "The value failed the database check",
    "Некорректный формат данных": "Invalid data format",
    "Внутренняя ошибка сервера. Попробуйте позже.": "Internal server error. Try again later.",
    "Некорректные данные запроса": "Invalid request data",
    "Запрос": "Request",
    "Пользователь с таким логином уже существует": "A user with this login already exists",
    "Пользователь с таким email уже существует": "A user with this email already exists",
    "Проект с таким названием уже существует": "A project with this name already exists",
    "В проекте уже есть хост с таким именем": "The project already has a host with this name",
    "Таймаут должен быть меньше интервала проверки": "The timeout must be less than the check interval",
    "Для TCP-проверки необходимо указать порт": "A port is required for the TCP check",
    "Нельзя удалить проект, в котором есть хосты": "Cannot delete a project that contains hosts",
    "Роль используется пользователями": "The role is assigned to users",
    # сообщения валидаторов Pydantic
    "не может быть пустым": "cannot be empty",
    "не короче 8 символов": "at least 8 characters",
    "должен содержать буквы и цифры": "must contain letters and digits",
    "допустимы латинские буквы, цифры, точка, дефис и подчёркивание (3–50 символов)": "allowed: Latin letters, digits, dot, hyphen and underscore (3–50 characters)",
    "слишком короткое значение": "the value is too short",
    "некорректный IPv4/IPv6-адрес": "invalid IPv4/IPv6 address",
    "URL должен начинаться с http:// или https://": "the URL must start with http:// or https://",
    "таймаут должен быть меньше интервала проверки": "the timeout must be less than the check interval",
    "для TCP-проверки укажите порт": "specify a port for the TCP check",
    # успешные ответы
    "Уведомление отправлено": "Notification sent",
    "Тестовое уведомление отправлено": "Test notification sent",
    "Отмечено как прочитанное": "Marked as read",
    "Пароль пользователя изменён": "The user's password has been changed",
    "Пользователь удалён": "User deleted",
    "Проект удалён": "Project deleted",
    "Хост удалён": "Host deleted",
    "Вы вышли из системы": "You have signed out",
    "Пароль изменён. Войдите снова на других устройствах.": "Password changed. Sign in again on your other devices.",
    "Токен активирован": "Token activated",
    "Токен отозван": "Token revoked",
    "Токен удалён": "Token deleted",
    # раздача frontend
    "Ресурс не найден": "Resource not found",
    "Frontend не собран. Выполните сборку (см. README) или откройте /api/docs.": "Frontend is not built. Build it (see README) or open /api/docs.",
}

# Динамические сообщения: шаблон с параметрами
EN_PATTERNS = [
    (re.compile(r"^Заявку в статусе «(.+)» нельзя перевести в «(.+)»$"),
     "A request in status “{1}” cannot be moved to “{2}”"),
    (re.compile(r"^В файле нет обязательных колонок: (.+)$"),
     "The file is missing required columns: {1}"),
    (re.compile(r"^Слишком много строк \(максимум (\d+)\)$"),
     "Too many rows (maximum {1})"),
]

FIELD_NAMES_EN = {
    "login": "Login", "email": "Email", "password": "Password", "full_name": "Full name", "name": "Name",
    "ip_address": "IP address", "cpu": "CPU", "ram_gb": "RAM", "storage_gb": "Storage",
    "interval_seconds": "Interval", "timeout_seconds": "Timeout", "port": "Port", "http_url": "URL",
    "description": "Description", "author": "Author",
}


def negotiate_lang(accept_language: str | None) -> str:
    """Первый язык из Accept-Language; поддерживаются ru и en, по умолчанию ru."""
    if not accept_language:
        return "ru"
    first = accept_language.split(",")[0].split(";")[0].strip().lower()
    return "en" if first.startswith("en") else "ru"


def tr(text: str, lang: str) -> str:
    if lang != "en" or not text:
        return text
    if text in EN_MESSAGES:
        return EN_MESSAGES[text]
    for pattern, template in EN_PATTERNS:
        match = pattern.match(text)
        if match:
            result = template
            for i, group in enumerate(match.groups(), start=1):
                result = result.replace(f"{{{i}}}", group)
            return result
    return text


async def localize_json_responses(request, call_next):
    """Переводит строку detail в JSON-ответах (ошибки и успешные сообщения) на язык клиента."""
    response = await call_next(request)
    lang = negotiate_lang(request.headers.get("accept-language"))
    if lang == "ru" or "application/json" not in response.headers.get("content-type", ""):
        return response
    body = b"".join([chunk async for chunk in response.body_iterator])
    try:
        data = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return Response(body, status_code=response.status_code, headers=dict(response.headers),
                        media_type=response.media_type)
    if isinstance(data, dict) and isinstance(data.get("detail"), str):
        data["detail"] = tr(data["detail"], lang)
        headers = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}
        return JSONResponse(data, status_code=response.status_code, headers=headers)
    return Response(body, status_code=response.status_code, headers=dict(response.headers),
                    media_type=response.media_type)