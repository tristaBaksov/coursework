import { useSearchParams, Link } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { Empty, ErrorBox, METHOD_TEXT, Pagination, Spinner, StatusBadge, fmtDate, fmtMs, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'

const LIMIT = 50
const toIso = (local) => (local ? new Date(local).toISOString() : undefined)

export default function Checks() {
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const projects = useApi('/api/projects')
  const filters = {
    host_id: params.get('host_id') || undefined,
    project_id: params.get('project_id') || undefined,
    status: params.get('status') || undefined,
    date_from: toIso(params.get('from')),
    date_to: toIso(params.get('to')),
    limit: LIMIT,
    offset: Number(params.get('offset') || 0),
  }
  const { data, error, loading, reload } = useApi('/api/checks', filters, { refreshMs: 20000 })
  const setParam = (k, v) => {
    const next = new URLSearchParams(params)
    v ? next.set(k, v) : next.delete(k)
    if (k !== 'offset') next.delete('offset')
    setParams(next, { replace: true })
  }
  const exportFile = (fmt) => api.download('/api/checks/export', { ...filters, limit: undefined, offset: undefined, fmt })
    .catch((e) => toast(e.message, 'error'))

  return (
    <>
      <div className="page-head">
        <div><h1>История проверок</h1><p>Результаты Health Check: статус, время отклика и ошибки.</p></div>
        <div className="actions">
          <button className="btn" onClick={() => exportFile('csv')}><Icon name="download" />CSV</button>
          <button className="btn" onClick={() => exportFile('xlsx')}><Icon name="download" />XLSX</button>
        </div>
      </div>
      <div className="card">
        <div className="toolbar">
          <select className="input" value={params.get('project_id') || ''} onChange={(e) => setParam('project_id', e.target.value)}>
            <option value="">Все проекты</option>
            {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select className="input" value={params.get('status') || ''} onChange={(e) => setParam('status', e.target.value)}>
            <option value="">Любой результат</option><option value="UP">доступен</option><option value="DOWN">недоступен</option>
          </select>
          <label className="small muted">с</label>
          <input type="datetime-local" className="input" value={params.get('from') || ''} onChange={(e) => setParam('from', e.target.value)} />
          <label className="small muted">по</label>
          <input type="datetime-local" className="input" value={params.get('to') || ''} onChange={(e) => setParam('to', e.target.value)} />
          {params.get('host_id') && <span className="tag accent">хост #{params.get('host_id')} <button className="btn btn-ghost btn-sm" onClick={() => setParam('host_id', '')}>×</button></span>}
          {params.toString() && <button className="btn btn-ghost" onClick={() => setParams({})}>Сбросить</button>}
        </div>
        <ErrorBox error={error} onRetry={reload} />
        {loading && !data ? <Spinner /> : !data?.items?.length ? <Empty icon="history" title="Проверок не найдено" /> : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Время</th><th>Хост</th><th>Проект</th><th>Метод</th><th>Результат</th><th>Отклик</th><th>Ошибка</th></tr></thead>
              <tbody>
                {data.items.map((c) => (
                  <tr key={c.id}>
                    <td className="nowrap small">{fmtDate(c.checked_at, true)}</td>
                    <td><Link to={`/hosts/${c.host_id}`}>{c.host_name}</Link><div className="mono faint">{c.ip_address}</div></td>
                    <td className="small">{c.project_name}</td>
                    <td className="small">{METHOD_TEXT[c.method]}</td>
                    <td><StatusBadge status={c.status} /></td>
                    <td className="nowrap">{fmtMs(c.response_ms)}</td>
                    <td className="small muted">{c.error_text || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pagination total={data?.total} limit={LIMIT} offset={filters.offset} onChange={(o) => setParam('offset', o)} />
      </div>
    </>
  )
}
