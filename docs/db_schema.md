# Схема базы данных (к разделу 3.2 «Реализация базы данных»)

СУБД: PostgreSQL 14+ (проверено на 16 в Docker и 17 локально). Схема создаётся SQL-миграциями из каталога
`migrations/` собственным раннером `python -m app.db.migrate`; применённые версии хранятся в `schema_migrations`.

| Миграция | Содержимое |
|----------|-----------|
| `001_init.sql` | 14 таблиц, первичные и внешние ключи, CHECK, UNIQUE, индексы |
| `002_functions_triggers.sql` | 4 триггерные функции, 4 триггера, 2 хранимые функции |
| `003_views.sql` | 4 представления |

Все идентификаторы — `GENERATED ALWAYS AS IDENTITY` (SMALLINT для справочников, INTEGER для сущностей,
BIGINT для быстрорастущих журналов). Время хранится в `TIMESTAMPTZ` (UTC).

## 1. Таблицы

### roles — роли пользователей
| Поле | Тип | Ограничения | Допустимые значения |
|------|-----|-------------|---------------------|
| id | SMALLINT | PK, identity | 1…32767 |
| name | VARCHAR(50) | NOT NULL, UNIQUE, CHECK | `admin`, `devops`, `support` |
| title | VARCHAR(100) | NOT NULL | «Администратор», «DevOps-инженер», «Специалист службы поддержки» |

### users — учётные записи
| Поле | Тип | Ограничения | Допустимые значения |
|------|-----|-------------|---------------------|
| id | INTEGER | PK, identity | |
| login | VARCHAR(50) | NOT NULL, UNIQUE, уникальный индекс по `lower(login)`, CHECK `^[A-Za-z0-9_.-]{3,50}$` | 3–50 символов |
| email | VARCHAR(100) | NOT NULL, UNIQUE, CHECK (строчные буквы, есть «@») | |
| password_hash | VARCHAR(255) | NOT NULL | bcrypt-хеш (cost 12) |
| full_name | VARCHAR(100) | NOT NULL, CHECK не пустое | |
| role_id | SMALLINT | NOT NULL, FK → roles(id) ON DELETE RESTRICT | |
| is_blocked | BOOLEAN | NOT NULL DEFAULT FALSE | |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |

### projects — проекты
| Поле | Тип | Ограничения |
|------|-----|-------------|
| id | INTEGER | PK, identity |
| name | VARCHAR(100) | NOT NULL, UNIQUE, CHECK не пустое |
| description | TEXT | NULL |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### user_projects — доступ пользователей к проектам (связь M:N)
| Поле | Тип | Ограничения |
|------|-----|-------------|
| user_id | INTEGER | PK (составной), FK → users ON DELETE CASCADE |
| project_id | INTEGER | PK (составной), FK → projects ON DELETE CASCADE |
| granted_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### environments — окружения
| Поле  | Тип          | Ограничения             | Допустимые значения                       |
| ----- | ------------ | ----------------------- | ----------------------------------------- |
| id    | SMALLINT     | PK, identity            |                                           |
| name  | VARCHAR(50)  | NOT NULL, UNIQUE, CHECK | `development`, `staging`, `production`    |
| title | VARCHAR(100) | NOT NULL                | «Разработка», «Тестирование», «Продакшен» |

### hosts — серверы, виртуальные машины, контейнеры
| Поле | Тип | Ограничения | Допустимые значения |
|------|-----|-------------|---------------------|
| id | INTEGER | PK, identity | |
| name | VARCHAR(100) | NOT NULL, UNIQUE (project_id, name) | |
| ip_address | INET | NOT NULL | IPv4/IPv6, проверяется типом СУБД |
| type | VARCHAR(20) | NOT NULL, CHECK | `physical`, `virtual`, `container` |
| cpu | SMALLINT | NOT NULL, CHECK | 1…1024 ядер |
| ram_gb | INTEGER | NOT NULL, CHECK | 1…65536 ГБ |
| storage_gb | INTEGER | NOT NULL, CHECK | 1…1048576 ГБ |
| status | VARCHAR(10) | NOT NULL DEFAULT 'UNKNOWN', CHECK | `UP`, `DOWN`, `UNKNOWN` |
| project_id | INTEGER | NOT NULL, FK → projects ON DELETE RESTRICT | |
| environment_id | SMALLINT | NOT NULL, FK → environments ON DELETE RESTRICT | |
| responsible_user_id | INTEGER | FK → users ON DELETE SET NULL | |
| location | VARCHAR(100) | NULL | ЦОД, стойка, зона |
| last_check_at | TIMESTAMPTZ | NULL | |
| created_at, updated_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |

### incidents — инциденты
| Поле | Тип | Ограничения | Допустимые значения |
|------|-----|-------------|---------------------|
| id | INTEGER | PK, identity | |
| host_id | INTEGER | NOT NULL, FK → hosts ON DELETE CASCADE | |
| description | TEXT | NOT NULL, CHECK не пустое | |
| status | VARCHAR(10) | NOT NULL DEFAULT 'open', CHECK | `open`, `closed` |
| source | VARCHAR(10) | NOT NULL DEFAULT 'auto', CHECK | `auto`, `manual` |
| created_by | INTEGER | FK → users ON DELETE SET NULL | NULL для автоматических |
| opened_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |
| closed_at | TIMESTAMPTZ | CHECK `incidents_closed_consistency` | NULL у открытого; ≥ opened_at у закрытого |

### health_check_settings — настройки проверки (1:1 с hosts)
| Поле | Тип | Ограничения | Допустимые значения |
|------|-----|-------------|---------------------|
| host_id | INTEGER | PK, FK → hosts ON DELETE CASCADE | |
| method | VARCHAR(10) | NOT NULL DEFAULT 'icmp', CHECK | `icmp`, `http`, `tcp` |
| interval_seconds | INTEGER | NOT NULL DEFAULT 60, CHECK | 10…86400 |
| timeout_seconds | INTEGER | NOT NULL DEFAULT 3, CHECK; CHECK timeout < interval | 1…60 |
| port | INTEGER | CHECK; обязателен для TCP (`hc_tcp_needs_port`) | 1…65535 |
| http_url | VARCHAR(500) | CHECK `^https?://` | |
| enabled | BOOLEAN | NOT NULL DEFAULT TRUE | |

### check_results — результаты проверок
| Поле | Тип | Ограничения |
|------|-----|-------------|
| id | BIGINT | PK, identity |
| host_id | INTEGER | NOT NULL, FK → hosts ON DELETE CASCADE |
| status | VARCHAR(10) | NOT NULL, CHECK `UP`/`DOWN` |
| method | VARCHAR(10) | NOT NULL, CHECK `icmp`/`http`/`tcp` |
| response_ms | NUMERIC(10,2) | CHECK ≥ 0 |
| error_text | TEXT | CHECK: обязателен при DOWN |
| checked_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### notifications — уведомления
| Поле        | Тип         | Ограничения                                                                     |
| ----------- | ----------- | ------------------------------------------------------------------------------- |
| id          | BIGINT      | PK, identity                                                                    |
| user_id     | INTEGER     | NOT NULL, FK → users ON DELETE CASCADE                                          |
| incident_id | INTEGER     | FK → incidents ON DELETE SET NULL                                               |
| kind        | VARCHAR(30) | NOT NULL, CHECK `incident_opened` / `incident_closed` / `info`                  |
| message     | TEXT        | NOT NULL                                                                        |
| is_read     | BOOLEAN     | NOT NULL DEFAULT FALSE                                                          |
| created_at  | TIMESTAMPTZ | NOT NULL DEFAULT now()                                                          |
|             |             | UNIQUE (user_id, incident_id, kind): одно уведомление каждого вида по инциденту |

### audit_log — журнал действий
`id BIGINT PK`, `user_id → users ON DELETE SET NULL`, `action VARCHAR(50) NOT NULL`, `entity VARCHAR(50) NOT NULL`,
`entity_id BIGINT`, `details JSONB`, `ip_address INET`, `created_at TIMESTAMPTZ`.

### access_requests — заявки пользователей
`id INTEGER PK`, `author VARCHAR(100) NOT NULL`, `contact_email VARCHAR(100)`, `description TEXT NOT NULL`,
`status VARCHAR(20)` ∈ {`new`, `token_issued`, `sent_to_admin`, `closed`, `rejected`},
`accepted_by → users ON DELETE SET NULL`, `created_at`.

### api_tokens — токены
`id INTEGER PK`, `request_id → access_requests ON DELETE SET NULL`, `created_by → users`, `token_hash CHAR(64) UNIQUE`
(SHA-256, сам токен в БД не хранится), `token_prefix VARCHAR(12)`, `status` ∈ {`issued`, `sent_to_admin`, `active`, `revoked`},
`received_by → users`, `created_at`, `sent_at`, `expires_at` (по умолчанию +90 дней).

### refresh_sessions — refresh-токены (для выхода и одноразового обновления)
`jti UUID PK`, `user_id → users ON DELETE CASCADE`, `expires_at`, `revoked BOOLEAN`, `created_at`.

### schema_migrations — версии миграций
`version VARCHAR(100) PK`, `applied_at TIMESTAMPTZ`.

## 2. Индексы

| Индекс | Таблица | Назначение |
|--------|---------|-----------|
| `incidents_one_open_per_host` | incidents | **частичный уникальный** `(host_id) WHERE status = 'open'` — не более одного открытого инцидента на хост, защита от дублей при параллельных проверках |
| `users_login_lower_idx` | users | уникальность логина без учёта регистра, поиск при входе |
| `hosts_ip_idx` | hosts | GiST `inet_ops` — поиск по адресам и подсетям |
| `hosts_name_lower_idx` | hosts | поиск по имени |
| `hosts_project_idx`, `hosts_environment_idx`, `hosts_status_idx`, `hosts_responsible_idx` | hosts | фильтры списка |
| `check_results_host_time_idx` | check_results | история хоста, последний результат (LATERAL) |
| `check_results_time_idx` | check_results | отчёты за период, очистка старых записей |
| `incidents_host_opened_idx`, `incidents_status_idx` | incidents | история инцидентов, список открытых |
| `notifications_user_unread_idx` | notifications | счётчик «колокольчика» |
| `audit_log_time_idx`, `audit_log_entity_idx`, `audit_log_user_idx` | audit_log | журнал с фильтрами |
| `user_projects_project_idx` | user_projects | проверка доступа к проекту |
| `access_requests_status_idx`, `api_tokens_status_idx` | заявки, токены | фильтр по статусу |

## 3. Триггеры и хранимые функции

| Объект | Тип | Назначение |
|--------|-----|-----------|
| `fn_incident_before_update` + `trg_incident_before_update` | BEFORE UPDATE ON incidents | автоматически ставит `closed_at = now()` при переводе в `closed`; запрещает повторно открыть закрытый инцидент |
| `fn_touch_updated_at` + `trg_hosts_touch` | BEFORE UPDATE ON hosts | обновляет `updated_at` только при изменении характеристик (не статуса) |
| `fn_apply_check_result` + `trg_check_results_apply` | AFTER INSERT ON check_results | переносит результат проверки в `hosts.status` и `hosts.last_check_at` |
| `fn_reset_status_on_hc_change` + `trg_hc_settings_change` | AFTER UPDATE ON health_check_settings | при смене метода/порта/URL сбрасывает статус хоста в `UNKNOWN` |
| `fn_incident_recipients(host_id)` | SQL-функция (STABLE) | получатели уведомлений: ответственный, DevOps проекта, администраторы (кроме заблокированных) |
| `fn_availability_report(from, to)` | SQL-функция (STABLE) | uptime %, средний отклик, число инцидентов и длительность простоя каждого хоста за период |

Пример работы триггера:

```sql
UPDATE incidents SET status = 'closed' WHERE host_id = 5 AND status = 'open' RETURNING id, closed_at;
-- closed_at заполнен триггером, приложение время не передаёт
```

## 4. Представления

| Представление | Содержимое |
|---------------|-----------|
| `v_host_status` | текущее состояние хоста: характеристики, проект, окружение, ответственный, настройки проверки, открытый инцидент, последний отклик и ошибка (LEFT JOIN LATERAL) |
| `v_host_availability` | uptime и средний отклик за всё время наблюдения (GROUP BY, агрегаты с FILTER) |
| `v_incident_details` | инциденты с длительностью и порядковым номером по хосту (оконная функция `row_number() OVER (PARTITION BY host_id)`) |
| `v_host_distribution` | распределение хостов и ресурсов по проектам и окружениям (CROSS JOIN + LEFT JOIN + GROUP BY) |

Дополнительно в запросах используются оконные функции `count(*) OVER ()` (пагинация с общим числом),
`lag()` (история смен состояния хоста) и `rank()` (рейтинг худших по доступности).

## 5. Целостность и транзакции

* связи поддерживаются внешними ключами с осмысленным `ON DELETE`: удаление хоста каскадно удаляет его
  проверки и инциденты; удаление проекта с хостами запрещено (`RESTRICT`); удаление пользователя снимает
  ответственность (`SET NULL`);
* групповые операции (перенос хостов в окружение, групповое удаление, импорт CSV, замена участников проекта,
  обработка результата проверки) выполняются в `async with conn.transaction()`;
* все запросы параметризованы (`$1, $2, …`), динамическая сортировка собирается только из белого списка.

Физическая схема: `docs/physical_schema.mmd` (Mermaid).
