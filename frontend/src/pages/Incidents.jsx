import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import {
  ConfirmDialog, Empty, EnvTag, ErrorBox, Field, Modal, Pagination, Spinner, StatusBadge,
  fmtDate, fmtDuration, fmtMs, useToast,
} from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'

const LIMIT = 30

export function Incidents() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const projects = useApi('/api/projects')
  const filters = {
    status: params.get('status') || undefined, project_id: params.get('project_id') || undefined,
    host_id: params.get('host_id') || undefined, limit: LIMIT, offset: Number(params.get('offset') || 0),
  }
  const { data, error, loading, reload } = useApi('/api/incidents', filters, { refreshMs: 10000 })
  const setParam = (k, v) => {
    const next = new URLSearchParams(params)
    v ? next.set(k, v) : next.delete(k)
    if (k !== 'offset') next.delete('offset')
    setParams(next, { replace: true })
  }
  return (
    <>
      <div className="page-head">
        <div><h1>Инциденты</h1><p>Сбои доступности, зарегистрированные автоматически или вручную.</p></div>
      </div>
      <div className="card">
        <div className="toolbar">
          {[['', 'Все'], ['open', 'Открытые'], ['closed', 'Закрытые']].map(([v, t]) => (
            <button key={v} className={`btn btn-sm ${(params.get('status') || '') === v ? 'btn-primary' : ''}`} onClick={() => setParam('status', v)}>{t}</button>
          ))}
          <select className="input" value={params.get('project_id') || ''} onChange={(e) => setParam('project_id', e.target.value)}>
            <option value="">Все проекты</option>
            {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
        <ErrorBox error={error} onRetry={reload} />
        {loading && !data ? <Spinner /> : !data?.items?.length ? <Empty icon="check" title="Инцидентов не найдено" /> : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>№</th><th>Хост</th><th>Проект</th><th>Описание</th><th>Статус</th><th>Открыт</th><th>Длительность</th><th>Источник</th></tr></thead>
              <tbody>
                {data.items.map((i) => (
                  <tr key={i.id} className="clickable" onClick={() => navigate(`/incidents/${i.id}`)}>
                    <td>#{i.id}</td>
                    <td><b>{i.host_name}</b><div className="mono faint">{i.ip_address}</div></td>
                    <td className="small">{i.project_name}<div><EnvTag name={i.environment_name} /></div></td>
                    <td className="small" style={{ maxWidth: 360 }}>{i.description}</td>
                    <td><span className={`tag ${i.status}`}>{i.status === 'open' ? 'открыт' : 'закрыт'}</span></td>
                    <td className="small nowrap">{fmtDate(i.opened_at)}</td>
                    <td className="small nowrap">{fmtDuration(i.duration_seconds)}</td>
                    <td className="small">{i.source === 'auto' ? 'Health Check' : i.created_by_name || 'вручную'}</td>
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

function NotifyDialog({ incident, onClose, onDone }) {
  const users = useApi('/api/users')
  const [form, setForm] = useState({ message: `Требуется реакция на инцидент по хосту ${incident.host_name}`, user_id: '' })
  const [error, setError] = useState(null)
  const send = async () => {
    try {
      await api.post(`/api/incidents/${incident.id}/notify`, { message: form.message, user_id: form.user_id ? Number(form.user_id) : null })
      onDone()
    } catch (e) { setError(e) }
  }
  return (
    <Modal title="Уведомить ответственное лицо" onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>Отмена</button><button className="btn btn-primary" onClick={send}><Icon name="send" />Отправить</button></>
    }>
      <div className="stack">
        <Field label="Получатель" hint="По умолчанию — ответственный за хост">
          <select className="input" value={form.user_id} onChange={(e) => setForm({ ...form, user_id: e.target.value })}>
            <option value="">Ответственный за хост</option>
            {(users.data || []).filter((u) => !u.is_blocked).map((u) => <option key={u.id} value={u.id}>{u.full_name} ({u.role_title})</option>)}
          </select>
        </Field>
        <Field label="Сообщение"><textarea className="input" value={form.message} maxLength={2000} onChange={(e) => setForm({ ...form, message: e.target.value })} /></Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  )
}

export function IncidentDetail() {
  const { id } = useParams()
  const { can } = useAuth()
  const toast = useToast()
  const { data: i, error, loading, reload } = useApi(`/api/incidents/${id}`, null, { refreshMs: 10000 })
  const [dialog, setDialog] = useState(null)
  if (loading && !i) return <Spinner />
  if (error && !i) return <ErrorBox error={error} />
  return (
    <>
      <div className="page-head">
        <div>
          <Link to="/incidents" className="small">← Все инциденты</Link>
          <div className="row" style={{ marginTop: 6 }}><h1>Инцидент #{i.id}</h1><span className={`tag ${i.status}`}>{i.status === 'open' ? 'открыт' : 'закрыт'}</span></div>
          <p>Хост <Link to={`/hosts/${i.host_id}`}>{i.host_name}</Link> · <span className="mono">{i.ip_address}</span> · {i.project_name} · <EnvTag name={i.environment_name} /></p>
        </div>
        <div className="actions">
          {can('admin') && <button className="btn" onClick={() => setDialog('notify')}><Icon name="send" />Уведомить ответственного</button>}
          {can('admin', 'devops') && i.status === 'open' && <button className="btn btn-primary" onClick={() => setDialog('close')}><Icon name="check" />Закрыть инцидент</button>}
        </div>
      </div>
      <div className="split">
        <div className="card card-pad">
          <h2 style={{ marginBottom: 14 }}>Сведения</h2>
          <dl className="kv">
            <dt>Описание</dt><dd>{i.description}</dd>
            <dt>Открыт</dt><dd>{fmtDate(i.opened_at, true)}</dd>
            <dt>Закрыт</dt><dd>{i.closed_at ? fmtDate(i.closed_at, true) : '—'}</dd>
            <dt>Длительность</dt><dd>{fmtDuration(i.duration_seconds)}{i.status === 'open' ? ' (продолжается)' : ''}</dd>
            <dt>Источник</dt><dd>{i.source === 'auto' ? 'Автоматически (Health Check)' : `Вручную: ${i.created_by_name || '—'}`}</dd>
            <dt>№ инцидента хоста</dt><dd>{i.host_incident_no}</dd>
          </dl>
        </div>
        <div className="card">
          <div className="card-head"><h2>Проверки в период инцидента</h2></div>
          {i.checks?.length ? (
            <div className="table-wrap" style={{ maxHeight: 420, overflowY: 'auto' }}><table className="table"><tbody>
              {i.checks.map((c, k) => (
                <tr key={k}><td className="small nowrap">{fmtDate(c.checked_at, true)}</td><td><StatusBadge status={c.status} /></td>
                  <td className="small">{c.status === 'UP' ? fmtMs(c.response_ms) : c.error_text}</td></tr>
              ))}
            </tbody></table></div>
          ) : <Empty title="Проверок нет" />}
        </div>
      </div>
      {dialog === 'close' && (
        <ConfirmDialog title="Закрытие инцидента" danger={false} confirmText="Закрыть" onClose={() => setDialog(null)}
          text="Закрыть инцидент вручную? Ответственные получат уведомление. Если хост всё ещё недоступен, следующая проверка откроет новый инцидент."
          onConfirm={async () => { await api.post(`/api/incidents/${id}/close`); toast('Инцидент закрыт'); reload() }} />
      )}
      {dialog === 'notify' && <NotifyDialog incident={i} onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast('Уведомление отправлено') }} />}
    </>
  )
}
