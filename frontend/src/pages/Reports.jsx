import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { Empty, EnvTag, ErrorBox, Spinner, fmtDuration, fmtMs, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { getLang, t } from '../i18n'

const pad = (n) => String(n).padStart(2, '0')
const localInput = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
const PRESETS = [['24 часа', 1], ['7 дней', 7], ['30 дней', 30]]

function uptimeColor(v) {
  if (v === null || v === undefined) return 'var(--unknown)'
  if (v >= 99) return 'var(--up)'
  if (v >= 95) return 'var(--warn)'
  return 'var(--down)'
}

export default function Reports() {
  const toast = useToast()
  const [range, setRange] = useState(() => ({ from: localInput(new Date(Date.now() - 7 * 864e5)), to: localInput(new Date()) }))
  const params = { date_from: new Date(range.from).toISOString(), date_to: new Date(range.to).toISOString() }
  const { data, error, loading, reload } = useApi('/api/reports/availability', params)
  const s = data?.summary || {}
  const preset = (days) => setRange({ from: localInput(new Date(Date.now() - days * 864e5)), to: localInput(new Date()) })
  const download = (fmt) => api.download('/api/reports/availability/export', { ...params, fmt }).catch((e) => toast(e.message, 'error'))

  return (
    <>
      <div className="page-head">
        <div><h1>{t('Отчёт по доступности')}</h1><p>{t('Uptime, количество и длительность инцидентов, распределение хостов. Агрегаты рассчитываются в PostgreSQL.')}</p></div>
        <div className="actions">
          <button className="btn" onClick={() => download('csv')}><Icon name="download" />CSV</button>
          <button className="btn btn-primary" onClick={() => download('xlsx')}><Icon name="download" />{t('Скачать XLSX')}</button>
        </div>
      </div>
      <div className="card toolbar" style={{ marginBottom: 16, borderBottom: '1px solid var(--border)' }}>
        <span className="small muted">{t('Период:')}</span>
        <input type="datetime-local" className="input" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} />
        <span className="small muted">—</span>
        <input type="datetime-local" className="input" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} />
        {PRESETS.map(([label, d]) => <button key={d} className="btn btn-sm" onClick={() => preset(d)}>{t(label)}</button>)}
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? <Spinner /> : data && (
        <>
          <div className="grid grid-4" style={{ marginBottom: 16 }}>
            <div className="card stat"><div className="stat-icon tone-up"><Icon name="activity" /></div><div><div className="value" style={{ color: uptimeColor(s.uptime_pct) }}>{s.uptime_pct ?? '—'}%</div><div className="label">{t('Средний uptime')}</div></div></div>
            <div className="card stat"><div className="stat-icon tone-accent"><Icon name="history" /></div><div><div className="value">{s.checks_total ?? 0}</div><div className="label">{t('Проверок за период')}</div></div></div>
            <div className="card stat"><div className="stat-icon tone-down"><Icon name="alert" /></div><div><div className="value">{s.incidents_total ?? 0}</div><div className="label">{t('Инцидентов')}</div></div></div>
            <div className="card stat"><div className="stat-icon tone-warn"><Icon name="x" /></div><div><div className="value" style={{ fontSize: 22 }}>{fmtDuration(s.downtime_seconds)}</div><div className="label">{t('Суммарный простой')}</div></div></div>
          </div>
          <div className="card" style={{ marginBottom: 16 }}>
            <div className="card-head"><h2>{t('Доступность хостов')}</h2></div>
            {!data.hosts.length ? <Empty title={t('Нет хостов')} /> : (
              <div className="table-wrap"><table className="table">
                <thead><tr><th>{t('Хост')}</th><th>{t('Проект')}</th><th>{t('Окружение')}</th><th>Uptime</th><th>{t('Проверок')}</th><th>{t('Ср. отклик')}</th><th>{t('Инцидентов')}</th><th>{t('Простой')}</th></tr></thead>
                <tbody>
                  {data.hosts.map((h) => (
                    <tr key={h.host_id}>
                      <td><Link to={`/hosts/${h.host_id}`}><b>{h.host_name}</b></Link><div className="mono faint">{h.ip_address}</div></td>
                      <td className="small">{h.project_name}</td>
                      <td><EnvTag name={h.environment_name} /></td>
                      <td style={{ minWidth: 150 }}>
                        <div className="row" style={{ gap: 8, flexWrap: 'nowrap' }}>
                          <div className="bar" style={{ flex: 1 }}><span style={{ width: `${h.uptime_pct ?? 0}%`, background: uptimeColor(h.uptime_pct) }} /></div>
                          <b style={{ color: uptimeColor(h.uptime_pct) }}>{h.uptime_pct ?? '—'}%</b>
                        </div>
                      </td>
                      <td>{h.checks_total}</td>
                      <td className="nowrap">{fmtMs(h.avg_response_ms)}</td>
                      <td>{h.incidents_count}</td>
                      <td className="nowrap">{fmtDuration(h.downtime_seconds)}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            )}
          </div>
          <div className="grid grid-2">
            <div className="card">
              <div className="card-head"><h2>{t('Uptime по дням')}</h2></div>
              <div className="card-pad">
                {!data.daily.length ? <Empty title={t('Нет проверок за период')} /> : data.daily.map((d) => (
                  <div className="bar-row" key={d.day}>
                    <span>{new Date(d.day).toLocaleDateString(getLang() === 'en' ? 'en-GB' : 'ru-RU')}</span>
                    <div className="bar"><span style={{ width: `${d.uptime_pct}%`, background: uptimeColor(d.uptime_pct) }} /></div>
                    <span className="right">{d.uptime_pct}%</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="card">
              <div className="card-head"><h2>{t('Распределение по проектам и окружениям')}</h2></div>
              <div className="table-wrap"><table className="table">
                <thead><tr><th>{t('Проект')}</th><th>{t('Окружение')}</th><th>{t('Хостов')}</th><th>UP / DOWN / ?</th><th>CPU / RAM</th></tr></thead>
                <tbody>
                  {data.distribution.filter((d) => d.hosts_total > 0).map((d, i) => (
                    <tr key={i}>
                      <td className="small">{d.project_name}</td><td><EnvTag name={d.environment_name} /></td><td>{d.hosts_total}</td>
                      <td className="small"><span style={{ color: 'var(--up)' }}>{d.hosts_up}</span> / <span style={{ color: 'var(--down)' }}>{d.hosts_down}</span> / {d.hosts_unknown}</td>
                      <td className="small nowrap">{d.cpu_total} {t('ядер')} · {d.ram_gb_total} {t('ГБ')}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            </div>
          </div>
        </>
      )}
    </>
  )
}