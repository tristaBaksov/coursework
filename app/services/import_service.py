"""Импорт хостов из CSV с построчной валидацией."""
import csv
import io

from asyncpg import Connection
from pydantic import ValidationError

from app.core.deps import CurrentUser
from app.core.errors import AppError
from app.repositories import hosts_repo, projects_repo
from app.schemas.hosts import HealthCheckSettings, HostIn
from app.services import access, audit_service
from app.services.host_service import default_health_settings

REQUIRED = ["name", "ip_address", "type", "cpu", "ram_gb", "storage_gb", "project", "environment"]
MAX_ROWS = 5000
TEMPLATE = (
    "name;ip_address;type;cpu;ram_gb;storage_gb;project;environment;location;check_method;port;http_url\n"
    "web-new-01;10.10.0.15;virtual;4;8;100;Сайт компании;production;DC-1;icmp;;\n"
)


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise AppError("Не удалось определить кодировку файла (ожидается UTF-8 или Windows-1251)", 422)


def _reader(text: str) -> csv.DictReader:
    first_line = text.splitlines()[0] if text else ""
    delimiter = ";" if first_line.count(";") >= first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise AppError(f"В файле нет обязательных колонок: {', '.join(missing)}", 422)
    return reader


def _error_text(exc: ValidationError) -> str:
    parts = []
    for e in exc.errors():
        field = ".".join(map(str, e["loc"]))
        message = e["msg"].removeprefix("Value error, ")
        parts.append(f"{field}: {message}" if field else message)
    return "; ".join(parts)


async def _parse_row(conn: Connection, user: CurrentUser, raw: dict, cache: dict) -> dict:
    project_name = (raw.get("project") or "").strip()
    env_name = (raw.get("environment") or "").strip()
    if project_name not in cache:
        cache[project_name] = await projects_repo.find_project_id_by_name(conn, project_name)
    if "env:" + env_name not in cache:
        cache["env:" + env_name] = await projects_repo.find_environment_id_by_name(conn, env_name)
    project_id, env_id = cache[project_name], cache["env:" + env_name]
    if project_id is None:
        raise ValueError(f"проект «{project_name}» не найден")
    if env_id is None:
        raise ValueError(f"окружение «{env_name}» не найдено")
    await access.ensure_project_write(conn, user, project_id)
    health = default_health_settings()
    if (raw.get("check_method") or "").strip():
        health |= {"method": raw["check_method"].strip().lower(), "port": (raw.get("port") or "").strip() or None,
                   "http_url": (raw.get("http_url") or "").strip() or None}
    host = HostIn(name=raw.get("name") or "", ip_address=raw.get("ip_address") or "", type=(raw.get("type") or "").strip(),
                  cpu=raw.get("cpu"), ram_gb=raw.get("ram_gb"), storage_gb=raw.get("storage_gb"),
                  project_id=project_id, environment_id=env_id, location=(raw.get("location") or "").strip() or None,
                  health_check=HealthCheckSettings(**health))
    return host.model_dump()


async def import_hosts(conn: Connection, user: CurrentUser, raw: bytes, dry_run: bool, ip: str | None) -> dict:
    reader = _reader(_decode(raw))
    valid, errors, cache, seen = [], [], {}, set()
    for line_no, row in enumerate(reader, start=2):
        if line_no - 1 > MAX_ROWS:
            raise AppError(f"Слишком много строк (максимум {MAX_ROWS})", 422)
        try:
            host = await _parse_row(conn, user, row, cache)
            key = (host["project_id"], host["name"].lower())
            if key in seen:
                raise ValueError("дубликат имени хоста в пределах проекта внутри файла")
            if await hosts_repo.name_exists(conn, host["project_id"], host["name"]):
                raise ValueError(f"хост «{host['name']}» уже есть в проекте")
            seen.add(key)
            valid.append((line_no, host))
        except ValidationError as exc:
            errors.append({"line": line_no, "error": _error_text(exc)})
        except (ValueError, AppError) as exc:
            errors.append({"line": line_no, "error": getattr(exc, "detail", None) or str(exc)})
    created = 0 if dry_run or errors else await _insert_all(conn, user, valid, ip)
    return {"total": len(valid) + len(errors), "valid": len(valid), "created": created,
            "errors": errors, "dry_run": dry_run}


async def _insert_all(conn: Connection, user: CurrentUser, rows: list[tuple[int, dict]], ip: str | None) -> int:
    """Все строки вставляются в одной транзакции: либо файл импортирован целиком, либо ничего."""
    async with conn.transaction():
        for _, host in rows:
            health = host.pop("health_check")
            host_id = await hosts_repo.insert_host(conn, host)
            await hosts_repo.upsert_health_settings(conn, host_id, health)
        await audit_service.log(conn, user.id, "import", "host", None, {"created": len(rows)}, ip)
    return len(rows)
