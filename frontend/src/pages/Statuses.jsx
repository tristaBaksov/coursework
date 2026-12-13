import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Empty, EnvTag, ErrorBox, STATUS_TEXT, Spinner, fmtAgo, fmtMs } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { t } from '../i18n'

export default function Statuses() {
  const navigate = useNavigate()
  const [project, setProject] = useState('')
  const projects = useApi('/api/projects')
  const { data, error, loading, reload } = useApi('/api/hosts', { limit: 1000, sort: 'status', direction: 'asc', project_id: project || undefined }, { refreshMs: 5000 })
  const items = data?.items || []
  const order = { DOWN: 0, UNKNOWN: 1, UP: 2 }
  const sorted = [...items].sort((a, b) => order[a.status] - order[b.status] || a.name.localeCompare(b.name))
  const counts = items.reduce((acc, h) => ({ ...acc, [h.status]: (acc[h.status] || 0) + 1 }), {})

  return (
    <>
      <div className="page-head">
        <div><h1>{t('Текущие статусы хостов')}</h1><p>{t('Обновление каждые 5 секунд. Недоступные хосты показаны первыми.')}</p></div>
        <div className="actions">
          <select className="input" value={project} onChange={(e) => setProject(e.target.value)} style={{ width: 220 }}>
            <option value="">{t('Все проекты')}</option>
            {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
      </div>
      <div className="row" style={{ marginBottom: 16 }}>
        {['UP', 'DOWN', 'UNKNOWN'].map((s) => <span key={s} className={`status ${s}`}>{t(STATUS_TEXT[s])}: {counts[s] || 0}</span>)}
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? <Spinner /> : !sorted.length ? <div className="card"><Empty icon="server" title={t('Нет хостов')} /></div> : (
        <div className="tiles">
          {sorted.map((h) => (
            <div key={h.id} className={`tile ${h.status}`} onClick={() => navigate(`/hosts/${h.id}`)}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span className="name">{h.name}</span><span className={`status ${h.status}`}>{t(STATUS_TEXT[h.status])}</span>
              </div>
              <div className="meta mono">{h.ip_address}</div>
              <div className="meta">{h.project_name} · <EnvTag name={h.environment_name} /></div>
              <div className="meta">{h.check_enabled ? `${fmtAgo(h.last_check_at)} · ${fmtMs(h.last_response_ms)}` : t('проверка выключена')}</div>
              {h.status === 'DOWN' && h.last_error && <div className="meta" style={{ color: 'var(--down)' }}>{h.last_error}</div>}
            </div>
          ))}
        </div>
      )}
    </>
  )
}