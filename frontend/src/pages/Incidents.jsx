import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import {
  ConfirmDialog, Empty, EnvTag, ErrorBox, Field, Modal, Pagination, Spinner, StatusBadge,
  fmtDate, fmtDuration, fmtMs, useToast,
} from '../components/ui'
import { useApi } from '../hooks/useApi'
import { ROLE_TITLES, useAuth } from '../hooks/useAuth'
import { t } from '../i18n'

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
        <div><h1>{t('Инциденты')}</h1><p>{t('Сбои доступности, зарегистрированные автоматически или вручную.')}</p></div>
      </div>
      <div className="card">
        <div className="toolbar">
          {[['', 'Все'], ['open', 'Открытые'], ['closed', 'Закрытые']].map(([v, label]) => (
            <button key={v} className={`btn btn-sm ${(params.get('status') || '') === v ? 'btn-primary' : ''}`} onClick={() => setParam('status', v)}>{t(label)}</button>
          ))}
          <select className="input" value={params.get('project_id') || ''} onChange={(e) => setParam('project_id', e.target.value)}>
            <option value="">{t('Все проекты')}</option>
            {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
        <ErrorBox error={error} onRetry={reload} />
        {loading && !data ? <Spinner /> : !data?.items?.length ? <Empty icon="check" title={t('Инцидентов не найдено')} /> : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>№</th><th>{t('Хост')}</th><th>{t('Проект')}</th><th>{t('Описание')}</th><th>{t('Статус')}</th><th>{t('Открыт')}</th><th>{t('Длительность')}</th><th>{t('Источник')}</th></tr></thead>
              <tbody>
                {data.items.map((i) => (
                  <tr key={i.id} className="clickable" onClick={() => navigate(`/incidents/${i.id}`)}>
                    <td>#{i.id}</td>
                    <td><b>{i.host_name}</b><div className="mono faint">{i.ip_address}</div></td>
                    <td className="small">{i.project_name}<div><EnvTag name={i.environment_name} /></div></td>
                    <td className="small" style={{ maxWidth: 360 }}>{i.description}</td>
                    <td><span className={`tag ${i.status}`}>{i.status === 'open' ? t('открыт') : t('закрыт')}</span></td>
                    <td className="small nowrap">{fmtDate(i.opened_at)}</td>
                    <td className="small nowrap">{fmtDuration(i.duration_seconds)}</td>
                    <td className="small">{i.source === 'auto' ? 'Health Check' : i.created_by_name || t('вручную')}</td>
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
  const [form, setForm] = useState({ message: t('Требуется реакция на инцидент по хосту {name}', { name: incident.host_name }), user_id: '' })
  const [error, setError] = useState(null)
  const send = async () => {
    try {
      await api.post(`/api/incidents/${incident.id}/notify`, { message: form.message, user_id: form.user_id ? Number(form.user_id) : null })
      onDone()
    } catch (e) { setError(e) }
  }
  return (
    <Modal title={t('Уведомить ответственное лицо')} onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>{t('Отмена')}</button><button className="btn btn-primary" onClick={send}><Icon name="send" />{t('Отправить')}</button></>
    }>
      <div className="stack">
        <Field label={t('Получатель')} hint={t('По умолчанию — ответственный за хост')}>
          <select className="input" value={form.user_id} onChange={(e) => setForm({ ...form, user_id: e.target.value })}>
            <option value="">{t('Ответственный за хост')}</option>
            {(users.data || []).filter((u) => !u.is_blocked).map((u) => <option key={u.id} value={u.id}>{u.full_name} ({t(ROLE_TITLES[u.role]) || u.role_title})</option>)}
          </select>
        </Field>
        <Field label={t('Сообщение')}><textarea className="input" value={form.message} maxLength={2000} onChange={(e) => setForm({ ...form, message: e.target.value })} /></Field>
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
          <Link to="/incidents" className="small">{t('← Все инциденты')}</Link>
          <div className="row" style={{ marginTop: 6 }}><h1>{t('Инцидент #{id}', { id: i.id })}</h1><span className={`tag ${i.status}`}>{i.status === 'open' ? t('открыт') : t('закрыт')}</span></div>
          <p>{t('Хост')} <Link to={`/hosts/${i.host_id}`}>{i.host_name}</Link> · <span className="mono">{i.ip_address}</span> · {i.project_name} · <EnvTag name={i.environment_name} /></p>
        </div>
        <div className="actions">
          {can('admin') && <button className="btn" onClick={() => setDialog('notify')}><Icon name="send" />{t('Уведомить ответственного')}</button>}
          {can('admin', 'devops') && i.status === 'open' && <button className="btn btn-primary" onClick={() => setDialog('close')}><Icon name="check" />{t('Закрыть инцидент')}</button>}
        </div>
      </div>
      <div className="split">
        <div className="card card-pad">
          <h2 style={{ marginBottom: 14 }}>{t('Сведения')}</h2>
          <dl className="kv">
            <dt>{t('Описание')}</dt><dd>{i.description}</dd>
            <dt>{t('Открыт')}</dt><dd>{fmtDate(i.opened_at, true)}</dd>
            <dt>{t('Закрыт')}</dt><dd>{i.closed_at ? fmtDate(i.closed_at, true) : '—'}</dd>
            <dt>{t('Длительность')}</dt><dd>{fmtDuration(i.duration_seconds)}{i.status === 'open' ? t(' (продолжается)') : ''}</dd>
            <dt>{t('Источник')}</dt><dd>{i.source === 'auto' ? t('Автоматически (Health Check)') : t('Вручную: {name}', { name: i.created_by_name || '—' })}</dd>
            <dt>{t('№ инцидента хоста')}</dt><dd>{i.host_incident_no}</dd>
          </dl>
        </div>
        <div className="card">
          <div className="card-head"><h2>{t('Проверки в период инцидента')}</h2></div>
          {i.checks?.length ? (
            <div className="table-wrap" style={{ maxHeight: 420, overflowY: 'auto' }}><table className="table"><tbody>
              {i.checks.map((c, k) => (
                <tr key={k}><td className="small nowrap">{fmtDate(c.checked_at, true)}</td><td><StatusBadge status={c.status} /></td>
                  <td className="small">{c.status === 'UP' ? fmtMs(c.response_ms) : c.error_text}</td></tr>
              ))}
            </tbody></table></div>
          ) : <Empty title={t('Проверок нет')} />}
        </div>
      </div>
      {dialog === 'close' && (
        <ConfirmDialog title={t('Закрытие инцидента')} danger={false} confirmText={t('Закрыть')} onClose={() => setDialog(null)}
          text={t('Закрыть инцидент вручную? Ответственные получат уведомление. Если хост всё ещё недоступен, следующая проверка откроет новый инцидент.')}
          onConfirm={async () => { await api.post(`/api/incidents/${id}/close`); toast(t('Инцидент закрыт')); reload() }} />
      )}
      {dialog === 'notify' && <NotifyDialog incident={i} onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast(t('Уведомление отправлено')) }} />}
    </>
  )
}