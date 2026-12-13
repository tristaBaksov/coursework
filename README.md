# HostMonitor — АИС учёта серверного оборудования и контроля доступности хостов

Курсовая работа по дисциплине «Системы управления базами данных».

Веб-система для учёта IT-инфраструктуры компании: серверы, виртуальные машины и контейнеры
группируются по проектам и окружениям (development / staging / production). Фоновая служба
периодически проверяет доступность хостов (ICMP, TCP, HTTP), фиксирует инциденты и уведомляет
ответственных. Права разграничены по ролям: администратор, DevOps-инженер, специалист поддержки.

## Возможности

* учёт хостов: имя, IP (тип `INET`), тип, CPU/RAM/диск, проект, окружение, ответственный, расположение;
* поиск по имени или IP, фильтры по проекту, окружению и статусу, сортировка, групповые операции;
* Health Check по расписанию (APScheduler): ICMP ping (Windows и Linux), TCP connect, HTTP; кнопки
  «Проверить сейчас» для хоста и для всех хостов;
* автоматическое открытие и закрытие инцидентов; не более одного открытого инцидента на хост
  (частичный уникальный индекс PostgreSQL); ручная регистрация инцидента;
* уведомления в системе (колокольчик) и по email: реальные адреса из профилей — через SMTP,
  адреса-заглушки (`*@hostmonitor.local` и т.п.) и пустой `SMTP_HOST` — демо-режим в `logs/emails.log`;
* заявки пользователей и API-токены (поддержка → администратор), токен хранится только хешем;
* отчёт по доступности (uptime %, инциденты, простой, распределение) — агрегаты в SQL;
  экспорт CSV/XLSX, импорт хостов из CSV с отчётом об ошибках по строкам;
* журнал действий; JWT access/refresh, bcrypt, блокировка пользователей;
* локализация RU/EN: переключатель языка в шапке и на экранах входа (выбор сохраняется),
  сообщения API переводятся по заголовку `Accept-Language`; данные остаются на русском.

## Технологии

| Слой | Технологии |
|------|-----------|
| Backend | Python 3.10+, FastAPI, asyncpg (**без ORM**, только SQL), Pydantic, APScheduler, PyJWT, bcrypt, httpx, openpyxl |
| БД | PostgreSQL 14+: CHECK, FK, частичный уникальный индекс, триггеры, хранимые функции, представления, оконные функции |
| Frontend | React 18, React Router, Vite; CSS-переменные, без UI-библиотек |
| Развёртывание | Docker Compose (PostgreSQL + backend + Nginx), systemd + Nginx (Linux), PowerShell + NSSM (Windows), GitHub Actions |

## Структура

```
app/
  api/routers/     эндпоинты FastAPI (вызывают только сервисы)
  core/            конфигурация, безопасность (JWT, bcrypt), зависимости и проверка ролей, обработка ошибок
  db/              пул asyncpg, раннер миграций (python -m app.db.migrate)
  repositories/    SQL-запросы по сущностям (функции не длиннее 15 строк)
  services/        бизнес-логика: доступ, хосты, Health Check, инциденты, уведомления, отчёты, импорт/экспорт
  scheduler/       задания APScheduler
  schemas/         Pydantic-схемы входа/выхода API
  seed.py          тестовые данные (python -m app.seed)
  main.py          приложение FastAPI, раздача frontend/dist
migrations/        001_init.sql, 002_functions_triggers.sql, 003_views.sql
frontend/          React SPA (src/pages, src/components, src/api, src/hooks), сборка в frontend/dist
tests/             pytest: аутентификация, права, Health Check и инциденты, функции
deploy/            docker (entrypoint), nginx (docker.conf, hostmonitor.conf), systemd (hostmonitor.service)
scripts/           install_linux.sh, setup_windows.ps1, run_windows.ps1, backup/restore (.sh/.ps1), check_no_orm.py
docs/              требования, схема БД, ключевые функции, сценарии, обоснование технологий, развёртывание
```

## Быстрый запуск (Windows, без Docker)

Нужны Python 3.10+ и PostgreSQL 14+ с созданной базой `hostmonitor`.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m app.db.migrate
python -m app.seed
uvicorn app.main:app --reload
```

Откройте http://127.0.0.1:8000/ (документация API: http://127.0.0.1:8000/api/docs).
Перед `python -m app.db.migrate` укажите в `.env` свой `DATABASE_URL`
(`postgresql://пользователь:пароль@localhost:5432/hostmonitor`).

То же скриптами: `powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -Seed`, затем
`powershell -ExecutionPolicy Bypass -File scripts\run_windows.ps1`.

## Linux без Docker

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # указать DATABASE_URL
python -m app.db.migrate
python -m app.seed
uvicorn app.main:app --reload
```

Установка как службы systemd с Nginx: `sudo bash scripts/install_linux.sh` (см. `docs/deployment.md`).

## Docker Compose (Linux и Windows)

```bash
cp .env.example .env            # задать JWT_SECRET
docker compose up -d --build
```

* интерфейс через Nginx: http://localhost:8080/, backend напрямую: http://localhost:8000/;
* миграции применяются при старте, пустая база заполняется тестовыми данными (`SEED_DEMO_DATA=true`);
* порты меняются переменными `HTTP_PORT` и `BACKEND_PORT`.

## Настройка `.env`

| Переменная | Назначение |
|-----------|-----------|
| `DATABASE_URL` | строка подключения к PostgreSQL |
| `JWT_SECRET` | секрет подписи JWT (длинная случайная строка) |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | время жизни токенов |
| `HEALTHCHECK_ENABLED` | включить фоновые проверки |
| `HEALTHCHECK_TICK_SECONDS` | как часто планировщик ищет хосты, которые пора проверить |
| `HEALTHCHECK_DEFAULT_INTERVAL`, `HEALTHCHECK_DEFAULT_TIMEOUT` | интервал и таймаут для новых хостов (для демонстрации уменьшите до 15–20 с) |
| `HEALTHCHECK_CONCURRENCY`, `HEALTHCHECK_RETENTION_DAYS` | параллельность проверок, срок хранения истории |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS` | почта; пустой `SMTP_HOST` — демо-режим (письма в `logs/emails.log`) |
| `CORS_ORIGINS` | разрешённые источники (например, Vite dev server) |
| `FRONTEND_DIST` | каталог собранного frontend |

## Миграции и тестовые данные

```bash
python -m app.db.migrate            # применить новые миграции (повторный запуск безопасен)
python -m app.db.migrate --status   # список миграций и отметки о применении
python -m app.seed                  # заполнить пустую базу
python -m app.seed --force          # очистить и заполнить заново
```

Тестовые учётные записи (только для учебного стенда):

| Логин | Пароль | Роль | Проекты |
|-------|--------|------|---------|
| admin | Admin123! | Администратор | все |
| devops1 | Devops123! | DevOps-инженер | Сайт компании, Мобильное приложение |
| devops2 | Devops234! | DevOps-инженер | Платёжный шлюз, Внутренний портал |
| support1 | Support123! | Поддержка | Сайт компании, Мобильное приложение, Внутренний портал |

Тестовые данные: 4 проекта, 18 хостов; доступные (127.0.0.1), недоступные (192.0.2.0/24, 203.0.113.5),
TCP на закрытый порт (127.0.0.1:1), хосты с выключенной проверкой; история проверок за 7 дней,
открытые и закрытые инциденты, уведомления, заявки и токен.

## Frontend в режиме разработки

Нужен Node.js 18+.

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173, запросы /api проксируются на http://127.0.0.1:8000
npm run build        # сборка в frontend/dist, которую отдаёт FastAPI или Nginx
```

Без Node.js сборку можно выполнить в Docker:
`docker run --rm -v "%cd%\frontend:/app" -w /app node:20-alpine sh -c "npm install && npm run build"`.

## Тесты

```bash
pip install -r requirements-dev.txt
# отдельная база для тестов (будет очищена!)
psql -U postgres -c "CREATE DATABASE hostmonitor_test"
set TEST_DATABASE_URL=postgresql://postgres:пароль@localhost:5432/hostmonitor_test   # Linux: export
pytest -q
python scripts/check_no_orm.py
```

## Резервное копирование

```bash
./scripts/backup.sh                       # Linux: backups/hostmonitor_ДАТА.dump, ротация 14 дней
./scripts/restore.sh backups/файл.dump
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts\backup.ps1
powershell -ExecutionPolicy Bypass -File scripts\restore.ps1 -File backups\файл.dump
```

Расписание (cron, Планировщик заданий Windows) — в `docs/deployment.md`.

## Документы для пояснительной записки

* `docs/REQUIREMENTS.md` — роли, сущности, функции, расхождения записки и вопросы;
* `docs/db_schema.md`, `docs/physical_schema.mmd` — схема БД (раздел 3.2);
* `docs/key_functions.md` — основные функции работы с БД (раздел 3.4, приложение А);
* `docs/tech_choice.md` — обоснование средств реализации (раздел 3.1);
* `docs/user_scenarios.md` — сценарии и контрольные примеры (раздел 4);
* `docs/deployment.md` — развёртывание, TLS, резервное копирование, типичные проблемы;
* `docs/diagrams/` — рисунки из записки.
