-- 002_functions_triggers: хранимые функции и триггеры

-- Автоматическое время закрытия инцидента и запрет повторного открытия закрытого инцидента
CREATE OR REPLACE FUNCTION fn_incident_before_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'closed' AND NEW.status = 'open' THEN
        RAISE EXCEPTION 'Закрытый инцидент % нельзя открыть повторно', OLD.id
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.status = 'open' AND NEW.status = 'closed' AND NEW.closed_at IS NULL THEN
        NEW.closed_at := now();
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_incident_before_update
    BEFORE UPDATE ON incidents
    FOR EACH ROW EXECUTE FUNCTION fn_incident_before_update();

-- Метка времени изменения хоста (изменения статуса проверкой не считаются редактированием)
CREATE OR REPLACE FUNCTION fn_touch_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_hosts_touch
    BEFORE UPDATE ON hosts
    FOR EACH ROW
    WHEN ((OLD.name, OLD.ip_address, OLD.type, OLD.cpu, OLD.ram_gb, OLD.storage_gb, OLD.project_id,
           OLD.environment_id, OLD.responsible_user_id, OLD.location)
          IS DISTINCT FROM
          (NEW.name, NEW.ip_address, NEW.type, NEW.cpu, NEW.ram_gb, NEW.storage_gb, NEW.project_id,
           NEW.environment_id, NEW.responsible_user_id, NEW.location))
    EXECUTE FUNCTION fn_touch_updated_at();

-- Результат проверки сразу переносится в текущий статус хоста
CREATE OR REPLACE FUNCTION fn_apply_check_result() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE hosts
       SET status = NEW.status, last_check_at = NEW.checked_at
     WHERE id = NEW.host_id
       AND (last_check_at IS NULL OR last_check_at <= NEW.checked_at);
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_check_results_apply
    AFTER INSERT ON check_results
    FOR EACH ROW EXECUTE FUNCTION fn_apply_check_result();

-- При смене метода проверки или ручном изменении статус хоста сбрасывается в UNKNOWN
CREATE OR REPLACE FUNCTION fn_reset_status_on_hc_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.method IS DISTINCT FROM OLD.method
       OR NEW.port IS DISTINCT FROM OLD.port
       OR NEW.http_url IS DISTINCT FROM OLD.http_url THEN
        UPDATE hosts SET status = 'UNKNOWN' WHERE id = NEW.host_id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_hc_settings_change
    AFTER UPDATE ON health_check_settings
    FOR EACH ROW EXECUTE FUNCTION fn_reset_status_on_hc_change();

-- Получатели уведомлений по хосту: ответственный, DevOps проекта, администраторы (только активные)
CREATE OR REPLACE FUNCTION fn_incident_recipients(p_host_id INTEGER)
RETURNS TABLE (user_id INTEGER, email VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT DISTINCT u.id, u.email
      FROM users u
      JOIN roles r ON r.id = u.role_id
      JOIN hosts h ON h.id = p_host_id
     WHERE NOT u.is_blocked
       AND (u.id = h.responsible_user_id
            OR r.name = 'admin'
            OR (r.name = 'devops' AND EXISTS (
                    SELECT 1 FROM user_projects up
                     WHERE up.user_id = u.id AND up.project_id = h.project_id)));
$$;

-- Доступность хостов за период: uptime по результатам проверок, число и длительность инцидентов
CREATE OR REPLACE FUNCTION fn_availability_report(p_from TIMESTAMPTZ, p_to TIMESTAMPTZ)
RETURNS TABLE (
    host_id INTEGER, host_name VARCHAR, ip_address INET, project_name VARCHAR,
    environment_name VARCHAR, checks_total BIGINT, checks_up BIGINT, uptime_pct NUMERIC,
    avg_response_ms NUMERIC, incidents_count BIGINT, downtime_seconds NUMERIC
)
LANGUAGE sql STABLE AS $$
    WITH cr AS (
        SELECT c.host_id,
               count(*) AS total,
               count(*) FILTER (WHERE c.status = 'UP') AS up,
               avg(c.response_ms) FILTER (WHERE c.status = 'UP') AS avg_ms
          FROM check_results c
         WHERE c.checked_at >= p_from AND c.checked_at < p_to
         GROUP BY c.host_id
    ), inc AS (
        SELECT i.host_id,
               count(*) AS cnt,
               sum(EXTRACT(EPOCH FROM LEAST(COALESCE(i.closed_at, now()), p_to)
                                    - GREATEST(i.opened_at, p_from))) AS down_s
          FROM incidents i
         WHERE i.opened_at < p_to AND COALESCE(i.closed_at, now()) > p_from
         GROUP BY i.host_id
    )
    SELECT h.id, h.name, h.ip_address, p.name, e.name,
           COALESCE(cr.total, 0), COALESCE(cr.up, 0),
           CASE WHEN COALESCE(cr.total, 0) = 0 THEN NULL
                ELSE round(100.0 * cr.up / cr.total, 2) END,
           round(cr.avg_ms, 2),
           COALESCE(inc.cnt, 0), round(COALESCE(inc.down_s, 0), 0)
      FROM hosts h
      JOIN projects p ON p.id = h.project_id
      JOIN environments e ON e.id = h.environment_id
      LEFT JOIN cr ON cr.host_id = h.id
      LEFT JOIN inc ON inc.host_id = h.id;
$$;
