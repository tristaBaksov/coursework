import { Link, useNavigate } from 'react-router-dom'
import Icon from '../components/Icon'
import { Empty, EnvTag, ErrorBox, Spinner, fmtAgo } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'
import { t } from '../i18n'

function Stat({ icon, tone, value, label, to }) {
  const navigate = useNavigate()
  return (
    <div className="card stat" style={{ cursor: to ? 'pointer' : 'default' }} onClick={() => to && navigate(to)}>
      <div className={`stat-icon tone-${tone}`}><Icon name={icon} /></div>
      <div><div className="value">{value ?? '—'}</div><div className="label">{label}</div></div>
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const { data, error, loading, reload } = useApi('/api/dashboard', null, { refreshMs: 10000 })
  const down = useApi('/api/hosts', { status: 'DOWN', limit: 8, sort: 'last_check', direction: 'desc' }, { refreshMs: 10000 })

  if (loading && !data) return <Spinner />
  const h = data?.hosts || {}
  const byProject = {}
  ;(data?.distribution || []).forEach((r) => {
    byProject[r.project_name] = byProject[r.project_name] || { total: 0, up: 0, down: 0, unknown: 0 }
    const p = byProject[r.project_name]
    p.total += r.hosts_total; p.up += r.hosts_up; p.down += r.hosts_down; p.unknown += r.hosts_unknown
  })

  return (
    <>
      <div className="page-head">
        <div>
          <h1>{t('Добрый день, {name}', { name: user.full_name.split(' ')[1] || user.full_name })}</h1>
          <p>{t('Состояние инфраструктуры обновляется автоматически каждые 10 секунд.')}</p>
        </div>
        <Link className="btn" to="/statuses"><Icon name="activity" />{t('Текущие статусы')}</Link>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <Stat icon="check" tone="up" value={h.up} label={t('Хостов доступно (UP)')} to="/hosts?status=UP" />
        <Stat icon="x" tone="down" value={h.down} label={t('Недоступно (DOWN)')} to="/hosts?status=DOWN" />
        <Stat icon="question" tone="unknown" value={h.unknown} label={t('Статус неизвестен')} to="/hosts?status=UNKNOWN" />
        <Stat icon="alert" tone="warn" value={data?.open_incidents} label={t('Открытых инцидентов')} to="/incidents?status=open" />
      </div>
      <div className="split">
        <div className="stack">
          <div className="card">
            <div className="card-head"><h2>{t('Недоступные хосты')}</h2><Link to="/hosts?status=DOWN" className="small">{t('Все')}</Link></div>
            {down.data?.items?.length ? (
              <div className="table-wrap"><table className="table"><tbody>
                {down.data.items.map((x) => (
                  <tr key={x.id}>
                    <td><Link to={`/hosts/${x.id}`}><b>{x.name}</b></Link><div className="faint mono">{x.ip_address}</div></td>
                    <td>{x.project_name}</td>
                    <td><EnvTag name={x.environment_name} /></td>
                    <td className="small muted">{x.last_error || '—'}</td>
                    <td className="small nowrap">{x.open_incident_id ? <Link to={`/incidents/${x.open_incident_id}`}>{t('инцидент #{id}', { id: x.open_incident_id })}</Link> : ''}</td>
                  </tr>
                ))}
              </tbody></table></div>
            ) : <Empty icon="check" title={t('Все контролируемые хосты доступны')} />}
          </div>
          <div className="card card-pad">
            <h2 style={{ marginBottom: 14 }}>{t('Хосты по проектам')}</h2>
            {Object.keys(byProject).length === 0 && <Empty title={t('Нет доступных проектов')} />}
            {Object.entries(byProject).map(([name, p]) => (
              <div className="bar-row" key={name}>
                <span className="nowrap" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{name}</span>
                <div className="bar" title={`UP ${p.up} / DOWN ${p.down} / UNKNOWN ${p.unknown}`}>
                  <span style={{ width: `${(p.up / (p.total || 1)) * 100}%`, background: 'var(--up)' }} />
                  <span style={{ width: `${(p.down / (p.total || 1)) * 100}%`, background: 'var(--down)' }} />
                  <span style={{ width: `${(p.unknown / (p.total || 1)) * 100}%`, background: 'var(--unknown)' }} />
                </div>
                <span className="right muted">{p.total}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="card-head"><h2>{t('Последние события')}</h2><Link to="/incidents" className="small">{t('Инциденты')}</Link></div>
          <div className="card-pad" style={{ paddingTop: 6 }}>
            {data?.events?.length ? (
              <ul className="timeline">
                {data.events.map((e) => (
                  <li key={e.id}>
                    <span className={`dot ${e.status}`} />
                    <div>
                      <Link to={`/incidents/${e.id}`}><b>{e.host_name}</b></Link>{' '}
                      <span className="muted">{e.status === 'open' ? t('стал недоступен') : t('инцидент закрыт')}</span>
                      <div className="small faint">{fmtAgo(e.at)}</div>
                    </div>
                  </li>
                ))}
              </ul>
            ) : <Empty title={t('Событий пока нет')} />}
          </div>
        </div>
      </div>
    </>
  )
}