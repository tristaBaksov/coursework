-- 003_views: представления для текущих статусов и аналитики

CREATE OR REPLACE VIEW v_host_status AS
SELECT h.id, h.name, h.ip_address, h.type, h.cpu, h.ram_gb, h.storage_gb, h.status,
       h.project_id, p.name AS project_name,
       h.environment_id, e.name AS environment_name,
       h.responsible_user_id, u.full_name AS responsible_name,
       h.location, h.last_check_at, h.created_at, h.updated_at,
       hc.method AS check_method, hc.interval_seconds, hc.timeout_seconds,
       hc.port AS check_port, hc.http_url AS check_url, COALESCE(hc.enabled, FALSE) AS check_enabled,
       oi.id AS open_incident_id, oi.opened_at AS open_incident_since,
       lr.response_ms AS last_response_ms, lr.error_text AS last_error
  FROM hosts h
  JOIN projects p ON p.id = h.project_id
  JOIN environments e ON e.id = h.environment_id
  LEFT JOIN users u ON u.id = h.responsible_user_id
  LEFT JOIN health_check_settings hc ON hc.host_id = h.id
  LEFT JOIN incidents oi ON oi.host_id = h.id AND oi.status = 'open'
  LEFT JOIN LATERAL (
        SELECT c.response_ms, c.error_text
          FROM check_results c
         WHERE c.host_id = h.id
         ORDER BY c.checked_at DESC
         LIMIT 1) lr ON TRUE;

-- Доступность за все время наблюдения
CREATE OR REPLACE VIEW v_host_availability AS
SELECT h.id AS host_id, h.name AS host_name, h.project_id,
       count(c.id) AS checks_total,
       count(c.id) FILTER (WHERE c.status = 'UP') AS checks_up,
       CASE WHEN count(c.id) = 0 THEN NULL
            ELSE round(100.0 * count(c.id) FILTER (WHERE c.status = 'UP') / count(c.id), 2)
       END AS uptime_pct,
       round(avg(c.response_ms) FILTER (WHERE c.status = 'UP'), 2) AS avg_response_ms,
       max(c.checked_at) AS last_checked_at
  FROM hosts h
  LEFT JOIN check_results c ON c.host_id = h.id
 GROUP BY h.id, h.name, h.project_id;

-- Инциденты с длительностью и порядковым номером по хосту (оконная функция)
CREATE OR REPLACE VIEW v_incident_details AS
SELECT i.id, i.host_id, h.name AS host_name, h.ip_address, h.project_id, p.name AS project_name,
       e.name AS environment_name, i.description, i.status, i.source,
       i.created_by, cu.full_name AS created_by_name,
       i.opened_at, i.closed_at,
       EXTRACT(EPOCH FROM (COALESCE(i.closed_at, now()) - i.opened_at))::BIGINT AS duration_seconds,
       row_number() OVER (PARTITION BY i.host_id ORDER BY i.opened_at) AS host_incident_no
  FROM incidents i
  JOIN hosts h ON h.id = i.host_id
  JOIN projects p ON p.id = h.project_id
  JOIN environments e ON e.id = h.environment_id
  LEFT JOIN users cu ON cu.id = i.created_by;

-- Распределение хостов по проектам и окружениям
CREATE OR REPLACE VIEW v_host_distribution AS
SELECT p.id AS project_id, p.name AS project_name, e.id AS environment_id, e.name AS environment_name,
       count(h.id) AS hosts_total,
       count(h.id) FILTER (WHERE h.status = 'UP') AS hosts_up,
       count(h.id) FILTER (WHERE h.status = 'DOWN') AS hosts_down,
       count(h.id) FILTER (WHERE h.status = 'UNKNOWN') AS hosts_unknown,
       COALESCE(sum(h.cpu), 0) AS cpu_total,
       COALESCE(sum(h.ram_gb), 0) AS ram_gb_total,
       COALESCE(sum(h.storage_gb), 0) AS storage_gb_total
  FROM projects p
 CROSS JOIN environments e
  LEFT JOIN hosts h ON h.project_id = p.id AND h.environment_id = e.id
 GROUP BY p.id, p.name, e.id, e.name;
