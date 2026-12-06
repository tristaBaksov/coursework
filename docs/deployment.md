# Развёртывание HostMonitor

## 1. Требования к серверу (по записке)

| Ресурс | Минимум |
|--------|---------|
| Процессор | 4 ядра |
| ОЗУ | 8 ГБ |
| Диск | 50 ГБ (история проверок растёт: ~1 строка на хост за интервал; хранится `HEALTHCHECK_RETENTION_DAYS`, по умолчанию 30 дней) |
| Сеть | 1 Гбит/с |
| ОС | Linux (Ubuntu 22.04+/Debian 12) или Windows 10/11, Windows Server 2019+ |
| ПО | Python 3.10+, PostgreSQL 14+, Nginx (опционально), Docker 24+ (для варианта А) |

Рабочее место пользователя: 2 ядра, 4 ГБ ОЗУ, экран от 1280×720, современный браузер.

## 2. Схема компонентов

```
 Браузер ──HTTPS──> Nginx ──/ (статика frontend/dist)
                      │
                      └──/api, /login, /profile, /health──> FastAPI (uvicorn/gunicorn)
                                                              │  ├─ APScheduler: Health Check каждые N с
                                                              │  │     ICMP (ping) / TCP / HTTP ──> контролируемые хосты
                                                              │  └─ SMTP или демо-лог logs/emails.log
                                                              └──asyncpg pool──> PostgreSQL
```

Без Nginx FastAPI сам отдаёт `frontend/dist` (`http://127.0.0.1:8000/`).

Важно: планировщик работает внутри процесса приложения, поэтому запускается **один** worker
(`-w 1`). Повторные инциденты при нескольких процессах всё равно исключены индексом СУБД, но проверки
выполнялись бы несколько раз.

## 3. Сравнение способов развёртывания

| Способ | Плюсы | Минусы | Когда выбрать |
|--------|-------|--------|---------------|
| А. Docker Compose | одна команда, одинаково на Linux и Windows, PostgreSQL и Nginx включены | нужен Docker; ICMP требует `NET_RAW` | демонстрация, учебный стенд, быстрый старт |
| Б. Linux + systemd + Nginx | нативная производительность, стандарт для серверов | больше ручной настройки | постоянная эксплуатация на сервере |
| В. Windows (venv, NSSM) | без Docker и WSL | Nginx для Windows ограничен; служба через NSSM | рабочая станция/сервер Windows |

## 4. Вариант А — Docker Compose (Linux и Windows с Docker Desktop)

```bash
cp .env.example .env              # Windows: copy .env.example .env
# в .env задать JWT_SECRET; DATABASE_URL для compose подставляется автоматически
docker compose up -d --build
docker compose ps                 # db, backend, nginx — healthy
```

* интерфейс через Nginx: http://localhost:8080/ (порт `HTTP_PORT`), backend напрямую: http://localhost:8000/ (`BACKEND_PORT`);
* миграции применяются автоматически при старте backend (`deploy/docker/entrypoint.sh`);
* при `SEED_DEMO_DATA=true` (по умолчанию) пустая база заполняется тестовыми данными;
* данные PostgreSQL — volume `pgdata`, журналы — volume `applogs`;
* backend собирается многоэтапно (Node → сборка frontend, Python → зависимости, slim-образ), работает от
  пользователя `app`, установлен `iputils-ping`, контейнеру добавлен `cap_add: NET_RAW`;
* остановка: `docker compose down` (данные сохраняются), полная очистка: `docker compose down -v`.

Внутри контейнера `127.0.0.1` — это сам контейнер backend, поэтому демо-хосты с адресом 127.0.0.1 будут UP,
а TCP-проверка порта PostgreSQL на 127.0.0.1 — нет (БД в отдельном контейнере `db`).

## 5. Вариант Б — Linux без контейнеров

1. Установить PostgreSQL 14+ и создать базу:
   ```bash
   sudo -u postgres psql -c "CREATE USER hostmonitor WITH PASSWORD 'strong-pass';"
   sudo -u postgres psql -c "CREATE DATABASE hostmonitor OWNER hostmonitor;"
   ```
2. Собрать frontend (на машине с Node.js 18+): `cd frontend && npm ci && npm run build`.
3. Запустить установщик из корня проекта: `sudo bash scripts/install_linux.sh`. Скрипт:
   ставит пакеты (python3-venv, iputils-ping, nginx, postgresql-client), создаёт системного пользователя
   `hostmonitor` без права входа (`/usr/sbin/nologin`), копирует проект в `/opt/hostmonitor`, создаёт venv,
   генерирует `JWT_SECRET` в `.env`, применяет миграции, устанавливает unit
   `deploy/systemd/hostmonitor.service` и конфигурацию `deploy/nginx/hostmonitor.conf`.
4. Указать `DATABASE_URL` в `/opt/hostmonitor/.env`, затем `sudo systemctl restart hostmonitor`.
5. Проверка: `systemctl status hostmonitor`, `curl http://127.0.0.1:8000/health`, `journalctl -u hostmonitor -f`.

Unit-файл: gunicorn с `UvicornWorker`, `EnvironmentFile`, `Restart=on-failure`, `ExecStartPre` — миграции,
`AmbientCapabilities=CAP_NET_RAW`, `NoNewPrivileges`, `ProtectSystem=full`.

## 6. Вариант В — Windows без контейнеров

1. Установить **PostgreSQL для Windows** (установщик EDB с postgresql.org/download/windows), запомнить
   пароль пользователя `postgres`, добавить `C:\Program Files\PostgreSQL\<версия>\bin` в PATH
   (нужно для pg_dump). Создать базу: `psql -U postgres -c "CREATE DATABASE hostmonitor"`.
2. Установить Python 3.10+ (отметить «Add python.exe to PATH»).
3. В PowerShell из корня проекта:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -Seed
   # отредактировать DATABASE_URL в .env, если пароль postgres не "postgres", и повторить команду
   powershell -ExecutionPolicy Bypass -File scripts\run_windows.ps1
   ```
   Или вручную:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   python -m app.db.migrate
   python -m app.seed
   uvicorn app.main:app --reload
   ```
4. **Служба Windows через NSSM** (https://nssm.cc):
   ```powershell
   nssm install HostMonitor "C:\hostmonitor\venv\Scripts\python.exe" "-m uvicorn app.main:app --host 0.0.0.0 --port 8000"
   nssm set HostMonitor AppDirectory C:\hostmonitor
   nssm set HostMonitor AppEnvironmentExtra PYTHONIOENCODING=utf-8
   nssm set HostMonitor AppStdout C:\hostmonitor\logs\service.log
   nssm set HostMonitor AppStderr C:\hostmonitor\logs\service.log
   nssm set HostMonitor Start SERVICE_AUTO_START
   nssm start HostMonitor
   ```
   Служба запускается без `--reload`. Разрешить порт в брандмауэре:
   `New-NetFirewallRule -DisplayName HostMonitor -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow`.

## 7. TLS (HTTPS)

Записка требует защищённого соединения при эксплуатации. На Linux с доменным именем:
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d hostmonitor.example.com
```
certbot добавит `listen 443 ssl`, сертификаты Let's Encrypt и редирект с HTTP; автопродление — systemd-таймер
certbot. В `deploy/nginx/hostmonitor.conf` есть закомментированный блок для ручной настройки сертификата.
После включения HTTPS добавьте адрес в `CORS_ORIGINS`, если frontend открывается с другого домена.

## 8. Резервное копирование

| Скрипт | Назначение |
|--------|-----------|
| `scripts/backup.sh [каталог] [дней]` | `pg_dump -Fc` в `backups/hostmonitor_ГГГГММДД_ЧЧММСС.dump`, удаление копий старше N дней |
| `scripts/restore.sh файл [DATABASE_URL]` | `pg_restore --clean --single-transaction` |
| `scripts/backup.ps1 -KeepDays 14` | то же для Windows |
| `scripts/restore.ps1 -File …dump [-DatabaseUrl …]` | восстановление на Windows |

Cron (Linux), ежедневно в 02:30:
```
30 2 * * * cd /opt/hostmonitor && ./scripts/backup.sh /opt/hostmonitor/backups 14 >> logs/backup.log 2>&1
```
Планировщик заданий Windows:
```
schtasks /Create /TN "HostMonitor Backup" /SC DAILY /ST 02:30 /RU SYSTEM /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\hostmonitor\scripts\backup.ps1"
```
Docker: `docker compose exec db pg_dump -U hostmonitor -Fc hostmonitor > backups/hm.dump`.

Проверка восстановления (выполнена): копия восстановлена в отдельную базу `hostmonitor_restore_check`,
количество хостов, проверок, инцидентов, пользователей и миграций совпало с исходной базой.

## 9. Типичные проблемы

| Проблема | Причина и решение |
|----------|-------------------|
| Все ICMP-проверки DOWN в контейнере | нет `iputils-ping` или права `NET_RAW`: в compose задано `cap_add: NET_RAW`; в Kubernetes добавить capability в securityContext |
| ICMP DOWN на Linux без контейнера | ping без setuid/capability: `sudo setcap cap_net_raw+ep /bin/ping` или `AmbientCapabilities=CAP_NET_RAW` в unit |
| Хост доступен, но ICMP DOWN | firewall хоста блокирует ICMP — используйте TCP- или HTTP-проверку |
| На Windows проверка медленная/таймаут на закрытом порту | Windows повторяет SYN к закрытым портам; это ожидаемо (таймаут = DOWN) |
| `password authentication failed` | неверный `DATABASE_URL` в `.env` |
| `Frontend не собран` на `/` | соберите `frontend/dist` (`npm run build`) или используйте Docker-образ |
| Кракозябры в консоли Windows | установите `PYTHONIOENCODING=utf-8` (уже сделано в `run_windows.ps1`) |
| 401 после смены `JWT_SECRET` | все токены стали недействительны — войдите заново |
| Порт 8000/8080 занят | задайте `BACKEND_PORT`/`HTTP_PORT` при `docker compose up` |
| Письма не приходят | без `SMTP_HOST` работает демо-режим: смотрите `logs/emails.log` |
