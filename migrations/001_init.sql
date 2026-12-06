-- 001_init: основные таблицы, ограничения целостности и индексы

CREATE TABLE roles (
    id     SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name   VARCHAR(50)  NOT NULL UNIQUE CHECK (name IN ('admin', 'devops', 'support')),
    title  VARCHAR(100) NOT NULL
);

CREATE TABLE users (
    id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login         VARCHAR(50)  NOT NULL CHECK (login ~ '^[A-Za-z0-9_.-]{3,50}$'),
    email         VARCHAR(100) NOT NULL CHECK (email = lower(email) AND position('@' IN email) > 1),
    password_hash VARCHAR(255) NOT NULL,
    full_name     VARCHAR(100) NOT NULL CHECK (length(trim(full_name)) > 0),
    role_id       SMALLINT     NOT NULL REFERENCES roles (id) ON DELETE RESTRICT,
    is_blocked    BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT users_login_key UNIQUE (login),
    CONSTRAINT users_email_key UNIQUE (email)
);
CREATE UNIQUE INDEX users_login_lower_idx ON users (lower(login));
CREATE INDEX users_role_idx ON users (role_id);

CREATE TABLE projects (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT projects_name_key UNIQUE (name)
);

CREATE TABLE user_projects (
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    project_id INTEGER NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, project_id)
);
CREATE INDEX user_projects_project_idx ON user_projects (project_id);

CREATE TABLE environments (
    id    SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name  VARCHAR(50)  NOT NULL UNIQUE CHECK (name IN ('development', 'staging', 'production')),
    title VARCHAR(100) NOT NULL
);

CREATE TABLE hosts (
    id                  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name                VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    ip_address          INET         NOT NULL,
    type                VARCHAR(20)  NOT NULL CHECK (type IN ('physical', 'virtual', 'container')),
    cpu                 SMALLINT     NOT NULL CHECK (cpu BETWEEN 1 AND 1024),
    ram_gb              INTEGER      NOT NULL CHECK (ram_gb BETWEEN 1 AND 65536),
    storage_gb          INTEGER      NOT NULL CHECK (storage_gb BETWEEN 1 AND 1048576),
    status              VARCHAR(10)  NOT NULL DEFAULT 'UNKNOWN' CHECK (status IN ('UP', 'DOWN', 'UNKNOWN')),
    project_id          INTEGER      NOT NULL REFERENCES projects (id) ON DELETE RESTRICT,
    environment_id      SMALLINT     NOT NULL REFERENCES environments (id) ON DELETE RESTRICT,
    responsible_user_id INTEGER      REFERENCES users (id) ON DELETE SET NULL,
    location            VARCHAR(100),
    last_check_at       TIMESTAMPTZ,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT hosts_project_name_key UNIQUE (project_id, name)
);
CREATE INDEX hosts_project_idx ON hosts (project_id);
CREATE INDEX hosts_environment_idx ON hosts (environment_id);
CREATE INDEX hosts_status_idx ON hosts (status);
CREATE INDEX hosts_responsible_idx ON hosts (responsible_user_id);
CREATE INDEX hosts_ip_idx ON hosts USING gist (ip_address inet_ops);
CREATE INDEX hosts_name_lower_idx ON hosts (lower(name) varchar_pattern_ops);

CREATE TABLE incidents (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    host_id     INTEGER     NOT NULL REFERENCES hosts (id) ON DELETE CASCADE,
    description TEXT        NOT NULL CHECK (length(trim(description)) > 0),
    status      VARCHAR(10) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    source      VARCHAR(10) NOT NULL DEFAULT 'auto' CHECK (source IN ('auto', 'manual')),
    created_by  INTEGER     REFERENCES users (id) ON DELETE SET NULL,
    opened_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at   TIMESTAMPTZ,
    CONSTRAINT incidents_closed_consistency CHECK (
        (status = 'open' AND closed_at IS NULL)
        OR (status = 'closed' AND closed_at IS NOT NULL AND closed_at >= opened_at)
    )
);
-- не более одного открытого инцидента на хост: защита от дублей на уровне СУБД
CREATE UNIQUE INDEX incidents_one_open_per_host ON incidents (host_id) WHERE status = 'open';
CREATE INDEX incidents_host_opened_idx ON incidents (host_id, opened_at DESC);
CREATE INDEX incidents_status_idx ON incidents (status, opened_at DESC);

CREATE TABLE health_check_settings (
    host_id          INTEGER      PRIMARY KEY REFERENCES hosts (id) ON DELETE CASCADE,
    method           VARCHAR(10)  NOT NULL DEFAULT 'icmp' CHECK (method IN ('icmp', 'http', 'tcp')),
    interval_seconds INTEGER      NOT NULL DEFAULT 60 CHECK (interval_seconds BETWEEN 10 AND 86400),
    timeout_seconds  INTEGER      NOT NULL DEFAULT 3 CHECK (timeout_seconds BETWEEN 1 AND 60),
    port             INTEGER      CHECK (port BETWEEN 1 AND 65535),
    http_url         VARCHAR(500) CHECK (http_url IS NULL OR http_url ~* '^https?://'),
    enabled          BOOLEAN      NOT NULL DEFAULT TRUE,
    CONSTRAINT hc_timeout_lt_interval CHECK (timeout_seconds < interval_seconds),
    CONSTRAINT hc_tcp_needs_port CHECK (method <> 'tcp' OR port IS NOT NULL)
);

CREATE TABLE check_results (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    host_id     INTEGER      NOT NULL REFERENCES hosts (id) ON DELETE CASCADE,
    status      VARCHAR(10)  NOT NULL CHECK (status IN ('UP', 'DOWN')),
    method      VARCHAR(10)  NOT NULL CHECK (method IN ('icmp', 'http', 'tcp')),
    response_ms NUMERIC(10, 2) CHECK (response_ms >= 0),
    error_text  TEXT,
    checked_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT check_results_error_on_down CHECK (status = 'UP' OR error_text IS NOT NULL)
);
CREATE INDEX check_results_host_time_idx ON check_results (host_id, checked_at DESC);
CREATE INDEX check_results_time_idx ON check_results (checked_at DESC);

CREATE TABLE notifications (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     INTEGER     NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    incident_id INTEGER     REFERENCES incidents (id) ON DELETE SET NULL,
    kind        VARCHAR(30) NOT NULL CHECK (kind IN ('incident_opened', 'incident_closed', 'info')),
    message     TEXT        NOT NULL,
    is_read     BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- одно уведомление одного вида по инциденту на пользователя: повторные проверки не создают дублей
    CONSTRAINT notifications_no_dup UNIQUE (user_id, incident_id, kind)
);
CREATE INDEX notifications_user_unread_idx ON notifications (user_id, is_read, created_at DESC);

CREATE TABLE audit_log (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    INTEGER     REFERENCES users (id) ON DELETE SET NULL,
    action     VARCHAR(50) NOT NULL,
    entity     VARCHAR(50) NOT NULL,
    entity_id  BIGINT,
    details    JSONB,
    ip_address INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX audit_log_time_idx ON audit_log (created_at DESC);
CREATE INDEX audit_log_entity_idx ON audit_log (entity, entity_id);
CREATE INDEX audit_log_user_idx ON audit_log (user_id, created_at DESC);

CREATE TABLE access_requests (
    id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    author        VARCHAR(100) NOT NULL CHECK (length(trim(author)) > 0),
    contact_email VARCHAR(100),
    description   TEXT         NOT NULL CHECK (length(trim(description)) > 0),
    status        VARCHAR(20)  NOT NULL DEFAULT 'new'
                  CHECK (status IN ('new', 'token_issued', 'sent_to_admin', 'closed', 'rejected')),
    accepted_by   INTEGER      REFERENCES users (id) ON DELETE SET NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX access_requests_status_idx ON access_requests (status, created_at DESC);

CREATE TABLE api_tokens (
    id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id   INTEGER     REFERENCES access_requests (id) ON DELETE SET NULL,
    created_by   INTEGER     REFERENCES users (id) ON DELETE SET NULL,
    token_hash   CHAR(64)    NOT NULL UNIQUE,
    token_prefix VARCHAR(12) NOT NULL,
    status       VARCHAR(20) NOT NULL DEFAULT 'issued'
                 CHECK (status IN ('issued', 'sent_to_admin', 'active', 'revoked')),
    received_by  INTEGER     REFERENCES users (id) ON DELETE SET NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at      TIMESTAMPTZ,
    expires_at   TIMESTAMPTZ NOT NULL DEFAULT now() + INTERVAL '90 days'
);
CREATE INDEX api_tokens_status_idx ON api_tokens (status);

CREATE TABLE refresh_sessions (
    jti        UUID        PRIMARY KEY,
    user_id    INTEGER     NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked    BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX refresh_sessions_user_idx ON refresh_sessions (user_id);
