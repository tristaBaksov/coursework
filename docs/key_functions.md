# Основные функции работы с БД (к разделу 3.4 и приложению А)

Доступ к PostgreSQL выполняется без ORM: драйвер **asyncpg**, пул соединений (`app/db/pool.py`),
параметризованные запросы `$1, $2, …` и транзакции `async with conn.transaction()`. SQL каждой сущности
собран в её репозитории (`app/repositories/*_repo.py`), бизнес-логика — в сервисах (`app/services`),
роутеры FastAPI вызывают только сервисы. Каждая функция ниже не длиннее 15 строк.

## 1. Поиск хостов с фильтрами и сортировкой — `hosts_repo.list_hosts`

```python
SORT_FIELDS = {"name": "v.name", "ip": "v.ip_address", "status": "v.status", "project": "v.project_name", ...}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

async def list_hosts(conn, user_id, is_admin, project_id, environment_id, status, search,
                     sort, direction, limit, offset):
    order = f"{SORT_FIELDS.get(sort, 'v.name')} {SORT_DIRECTIONS.get(direction, 'ASC')}"
    name_like = like_pattern(search) if search else None
    ip_like = like_pattern(search, prefix_only=True) if search else None
    return await conn.fetch(LIST_SQL.format(order=order), user_id, is_admin, project_id,
                            environment_id, status, name_like, ip_like, limit, offset)
```

Запрос `LIST_SQL` читает представление `v_host_status`:

```sql
SELECT v.*, count(*) OVER () AS total_count
  FROM v_host_status v
 WHERE ($2::boolean OR v.project_id IN (SELECT project_id FROM user_projects WHERE user_id = $1))
   AND ($3::int IS NULL OR v.project_id = $3)
   AND ($4::int IS NULL OR v.environment_id = $4)
   AND ($5::text IS NULL OR v.status = $5)
   AND ($6::text IS NULL OR v.name ILIKE $6 ESCAPE '\' OR host(v.ip_address) LIKE $7 ESCAPE '\')
 ORDER BY {order} NULLS LAST, v.id
 LIMIT $8 OFFSET $9
```

Пояснение: все значения от пользователя передаются параметрами. Подставляется в текст только `ORDER BY`,
и только из белого списка `SORT_FIELDS`, поэтому SQL-инъекция невозможна. Условие `$2 OR project_id IN (…)`
ограничивает выборку проектами, к которым у пользователя есть доступ. Оконная функция `count(*) OVER ()`
возвращает общее число строк для пагинации без второго запроса. Спецсимволы `%` и `_` в строке поиска
экранируются функцией `like_pattern`.

## 2. Добавление хоста — `hosts_repo.insert_host`

```python
INSERT_SQL = """
INSERT INTO hosts (name, ip_address, type, cpu, ram_gb, storage_gb, project_id, environment_id,
                   responsible_user_id, location)
VALUES ($1, $2::inet, $3, $4, $5, $6, $7, $8, $9, $10)
RETURNING id"""

async def insert_host(conn, h: dict) -> int:
    return await conn.fetchval(
        INSERT_SQL, h["name"], h["ip_address"], h["type"], h["cpu"], h["ram_gb"], h["storage_gb"],
        h["project_id"], h["environment_id"], h.get("responsible_user_id"), h.get("location"),
    )
```

Пояснение: `RETURNING id` возвращает ключ, сгенерированный `GENERATED ALWAYS AS IDENTITY`. IP приводится к
типу `INET`, поэтому некорректный адрес отклонит сама СУБД. Значения проверяются ограничениями CHECK
(тип, диапазоны CPU/RAM), уникальность имени в проекте — `UNIQUE (project_id, name)`. В сервисе вставка хоста
и его настроек Health Check выполняется в одной транзакции вместе с записью в журнал действий.

## 3. Удаление хоста — `hosts_repo.delete_host` и сервис

```python
async def delete_host(conn, host_id: int) -> bool:
    result = await conn.execute("DELETE FROM hosts WHERE id = $1", host_id)
    return result == "DELETE 1"

async def delete_host(conn, user, host_id, ip):           # host_service
    host = await access.host_for_write(conn, user, host_id)
    async with conn.transaction():
        if not await hosts_repo.delete_host(conn, host_id):
            raise NotFound("Хост не найден")
        await audit_service.log(conn, user.id, "delete", "host", host_id, {"name": host["name"]}, ip)
```

Пояснение: `access.host_for_write` проверяет, что администратор или DevOps-инженер назначен на проект хоста
(иначе 403). Связанные результаты проверок, настройки и инциденты удаляются каскадно (`ON DELETE CASCADE`).
Удаление и запись аудита фиксируются одной транзакцией.

## 4. Открытие инцидента без дублей — `incidents_repo.open_incident`

```python
async def open_incident(conn, host_id, description, source="auto", created_by=None) -> int | None:
    return await conn.fetchval(
        """INSERT INTO incidents (host_id, description, source, created_by)
           VALUES ($1, $2, $3, $4)
           ON CONFLICT (host_id) WHERE status = 'open' DO NOTHING
           RETURNING id""",
        host_id, description, source, created_by,
    )
```

Пояснение: частичный уникальный индекс `incidents_one_open_per_host (host_id) WHERE status = 'open'`
гарантирует на уровне СУБД не более одного открытого инцидента на хост. При повторной или параллельной
проверке `ON CONFLICT … DO NOTHING` не вставляет строку, функция возвращает `None`, и уведомления
повторно не отправляются. Автотест запускает 8 параллельных проверок — создаётся ровно один инцидент.

## 5. Закрытие инцидента — `incidents_repo.close_open_incident`

```python
async def close_open_incident(conn, host_id: int) -> int | None:
    return await conn.fetchval(
        "UPDATE incidents SET status = 'closed' WHERE host_id = $1 AND status = 'open' RETURNING id",
        host_id,
    )
```

Пояснение: время закрытия `closed_at` проставляет триггер `trg_incident_before_update`
(функция `fn_incident_before_update`), он же запрещает повторно открыть закрытый инцидент. Если открытого
инцидента нет, функция возвращает `None` — уведомление о восстановлении не отправляется.

## 6. Обработка результата проверки — `healthcheck_service.record_result`

```python
async def record_result(conn, host: dict, result: ProbeResult) -> tuple:
    """Одна транзакция: запись результата, открытие или закрытие инцидента, уведомления."""
    status, emails = ("UP" if result.ok else "DOWN"), []
    async with conn.transaction():
        await checks_repo.insert_result(conn, host["id"], status, host["method"], result.response_ms, result.error)
        if result.ok:
            incident_id = await incidents_repo.close_open_incident(conn, host["id"])
            kind, message = "incident_closed", f"Хост «{host['name']}» ({host['ip']}) снова доступен."
        else:
            incident_id = await incidents_repo.open_incident(conn, host["id"], f"Хост недоступен. {result.error}")
            kind, message = "incident_opened", f"Хост «{host['name']}» ({host['ip']}) недоступен: {result.error}"
        if incident_id is not None:
            emails = await notification_service.notify_incident(conn, host["id"], incident_id, kind, message)
    return status, incident_id, kind, message, emails
```

Пояснение: реализует схему алгоритма (рисунок 2.4 записки). Вставка в `check_results` запускает триггер
`trg_check_results_apply`, который обновляет `hosts.status` и `hosts.last_check_at`. При UP закрывается
открытый инцидент, при DOWN открывается новый (если его ещё нет). Всё выполняется атомарно; письма
отправляются уже после фиксации транзакции.

## 7. Уведомление ответственных — `notifications_repo.create_for_recipients`

```python
async def create_for_recipients(conn, host_id, incident_id, kind, message):
    return await conn.fetch(
        """INSERT INTO notifications (user_id, incident_id, kind, message)
           SELECT r.user_id, $2, $3, $4 FROM fn_incident_recipients($1) r
           ON CONFLICT (user_id, incident_id, kind) DO NOTHING
           RETURNING user_id, (SELECT email FROM users WHERE id = user_id) AS email""",
        host_id, incident_id, kind, message,
    )
```

Пояснение: получатели вычисляет хранимая функция `fn_incident_recipients` (ответственный за хост, DevOps
проекта, администраторы, кроме заблокированных). Групповая вставка `INSERT … SELECT` создаёт уведомления
одним запросом, `UNIQUE (user_id, incident_id, kind)` исключает дубли, `RETURNING` возвращает адреса для email.

## 8. Групповой перенос хостов в окружение — `host_service.bulk_set_environment`

```python
async def bulk_set_environment(conn, user, host_ids, env_id, ip) -> int:
    await access.ensure_hosts_write(conn, user, host_ids)
    if env_id not in {e["id"] for e in await projects_repo.list_environments(conn)}:
        raise AppError("Окружение не найдено", 422)
    async with conn.transaction():
        count = await hosts_repo.bulk_set_environment(conn, host_ids, env_id)
        await audit_service.log(conn, user.id, "bulk_environment", "host", None,
                                {"host_ids": host_ids, "environment_id": env_id}, ip)
    return count

async def bulk_set_environment(conn, host_ids, environment_id) -> int:   # hosts_repo
    result = await conn.execute(
        "UPDATE hosts SET environment_id = $2 WHERE id = ANY($1::int[])", host_ids, environment_id)
    return int(result.split()[-1])
```

Пояснение: список идентификаторов передаётся одним параметром-массивом (`ANY($1::int[])`), без сборки строки
`IN (…)`. Перед изменением проверяются права на проект каждого хоста; изменение и аудит — в одной транзакции.

## 9. Отчёт по доступности (агрегаты в СУБД)

Uptime, число и длительность инцидентов считает хранимая функция `fn_availability_report(from, to)`
(`migrations/002_functions_triggers.sql`): `count(*) FILTER (WHERE status = 'UP')`, `GROUP BY host_id`,
пересечение интервалов инцидентов с периодом через `LEAST/GREATEST`. В Python результат только
форматируется в JSON, CSV или XLSX.
