#!/usr/bin/env bash
# Восстановление БД из резервной копии.
# Использование: scripts/restore.sh <файл.dump> [DATABASE_URL целевой базы]
# Объекты целевой базы пересоздаются (--clean), восстановление идёт одной транзакцией.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FILE="${1:?Укажите файл резервной копии}"
TARGET="${2:-${DATABASE_URL:-}}"
if [ -z "$TARGET" ] && [ -f "$ROOT/.env" ]; then
    TARGET=$(grep -E '^DATABASE_URL=' "$ROOT/.env" | cut -d= -f2-)
fi
: "${TARGET:?Не задана строка подключения}"
[ -f "$FILE" ] || { echo "Файл не найден: $FILE" >&2; exit 1; }
pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction --dbname="$TARGET" "$FILE"
echo "База восстановлена из $FILE"
