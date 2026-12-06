"""Простой раннер миграций: python -m app.db.migrate [--status]"""
import asyncio
import re
import sys
from pathlib import Path

import asyncpg

from app.core.config import BASE_DIR, get_settings

MIGRATIONS_DIR = BASE_DIR / "migrations"
FILE_PATTERN = re.compile(r"^(\d{3})_[\w-]+\.sql$")
LOCK_KEY = 74_201_001  # ключ advisory-блокировки, чтобы два процесса не применяли миграции одновременно

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    VARCHAR(100) PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
)"""


def discover(directory: Path = MIGRATIONS_DIR) -> list[Path]:
    files = [p for p in directory.iterdir() if FILE_PATTERN.match(p.name)]
    return sorted(files, key=lambda p: p.name)


async def applied_versions(conn: asyncpg.Connection) -> set[str]:
    rows = await conn.fetch("SELECT version FROM schema_migrations")
    return {r["version"] for r in rows}


async def apply_one(conn: asyncpg.Connection, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    async with conn.transaction():
        await conn.execute(sql)
        await conn.execute("INSERT INTO schema_migrations (version) VALUES ($1)", path.stem)


async def migrate(dsn: str | None = None, verbose: bool = True) -> list[str]:
    conn = await asyncpg.connect(dsn or get_settings().database_url)
    try:
        await conn.execute("SELECT pg_advisory_lock($1)", LOCK_KEY)
        await conn.execute(CREATE_TABLE_SQL)
        done = await applied_versions(conn)
        applied = []
        for path in discover():
            if path.stem in done:
                continue
            await apply_one(conn, path)
            applied.append(path.stem)
            if verbose:
                print(f"  применена миграция {path.name}")
        return applied
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", LOCK_KEY)
        await conn.close()


async def status(dsn: str | None = None) -> None:
    conn = await asyncpg.connect(dsn or get_settings().database_url)
    try:
        await conn.execute(CREATE_TABLE_SQL)
        done = await applied_versions(conn)
    finally:
        await conn.close()
    for path in discover():
        mark = "+" if path.stem in done else " "
        print(f"[{mark}] {path.name}")


def main() -> None:
    if "--status" in sys.argv:
        asyncio.run(status())
        return
    print("Применение миграций...")
    applied = asyncio.run(migrate())
    print(f"Готово. Новых миграций: {len(applied)}" if applied else "База данных в актуальном состоянии.")


if __name__ == "__main__":
    main()
