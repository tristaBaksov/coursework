#!/usr/bin/env bash
# Установка HostMonitor на Linux (Debian/Ubuntu) без контейнеров.
# Запуск из корня проекта: sudo bash scripts/install_linux.sh
set -euo pipefail

APP_DIR=/opt/hostmonitor
APP_USER=hostmonitor
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"

if [ "$(id -u)" -ne 0 ]; then
    echo "Запустите скрипт от root (sudo)." >&2
    exit 1
fi

echo "==> Установка системных пакетов"
apt-get update -y
apt-get install -y python3 python3-venv python3-pip postgresql-client iputils-ping nginx rsync curl

echo "==> Пользователь без права входа: $APP_USER"
id -u "$APP_USER" >/dev/null 2>&1 || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"

echo "==> Копирование файлов в $APP_DIR"
mkdir -p "$APP_DIR/logs" "$APP_DIR/backups"
rsync -a --exclude venv --exclude .git --exclude node_modules --exclude logs --exclude backups \
      --exclude .env "$SRC_DIR/" "$APP_DIR/"

echo "==> Виртуальное окружение и зависимости"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

if [ ! -f "$APP_DIR/.env" ]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
    SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
    sed -i "s#^JWT_SECRET=.*#JWT_SECRET=${SECRET}#" "$APP_DIR/.env"
    echo "!! Создан $APP_DIR/.env: укажите DATABASE_URL и SMTP, затем: systemctl restart hostmonitor"
fi
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 600 "$APP_DIR/.env"

if [ ! -f "$APP_DIR/frontend/dist/index.html" ]; then
    echo "!! frontend/dist не найден. Соберите интерфейс (cd frontend && npm ci && npm run build)"
fi

echo "==> Применение миграций"
sudo -u "$APP_USER" env $(grep -v '^#' "$APP_DIR/.env" | xargs) "$APP_DIR/venv/bin/python" -m app.db.migrate

echo "==> Установка unit-файла systemd"
install -m 644 "$APP_DIR/deploy/systemd/hostmonitor.service" /etc/systemd/system/hostmonitor.service
systemctl daemon-reload
systemctl enable --now hostmonitor

echo "==> Настройка Nginx"
install -m 644 "$APP_DIR/deploy/nginx/hostmonitor.conf" /etc/nginx/sites-available/hostmonitor.conf
ln -sf /etc/nginx/sites-available/hostmonitor.conf /etc/nginx/sites-enabled/hostmonitor.conf
nginx -t && systemctl reload nginx

echo "==> Проверка"
sleep 3
curl -fsS http://127.0.0.1:8000/health && echo
echo "Готово. Тестовые данные (по желанию):"
echo "  cd $APP_DIR && sudo -u $APP_USER env \$(grep -v '^#' .env | xargs) ./venv/bin/python -m app.seed"
