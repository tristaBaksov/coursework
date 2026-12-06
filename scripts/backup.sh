#!/usr/bin/env bash
# Резервная копия БД: pg_dump (custom format) с отметкой времени и ротацией старых копий.
# Использование: scripts/backup.sh [каталог] [дней_хранения]
# Строка подключения берётся из DATABASE_URL или из .env в корне проекта.
# Пример cron (ежедневно в 02:30):
#   30 2 * * * cd /opt/hostmonitor && ./scripts/backup.sh /opt/hostmonitor/backups 14 >> logs/backup.log 2>&1
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${1:-$ROOT/backups}"
KEEP_DAYS="${2:-14}"
if [ -z "${DATABASE_URL:-}" ] && [ -f "$ROOT/.env" ]; then
    DATABASE_URL=$(grep -E '^DATABASE_URL=' "$ROOT/.env" | cut -d= -f2-)
fi
: "${DATABASE_URL:?Не задан DATABASE_URL}"
mkdir -p "$BACKUP_DIR"
FILE="$BACKUP_DIR/hostmonitor_$(date +%Y%m%d_%H%M%S).dump"
pg_dump --format=custom --no-owner --no-privileges --file="$FILE" "$DATABASE_URL"
echo "Создана резервная копия: $FILE ($(du -h "$FILE" | cut -f1))"
find "$BACKUP_DIR" -name 'hostmonitor_*.dump' -type f -mtime +"$KEEP_DAYS" -print -delete \
    | sed 's/^/Удалена старая копия: /'
