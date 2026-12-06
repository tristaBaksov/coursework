import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import LineChart from '../components/LineChart'
import {
  ConfirmDialog, Empty, EnvTag, ErrorBox, Field, METHOD_TEXT, Modal, Spinner, StatusBadge, TYPE_TEXT,
  fmtAgo, fmtDate, fmtDuration, fmtMs, useToast,
} from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'

function IncidentDialog({ host, onClose, onDone }) {
  const [text, setText] = useState('')
  const [error, setError] = useState(null)
  const save = async () => {
    if (text.trim().length < 3) { setError(new Error('Опишите инцидент (не менее 3 символов)')); return }
    try {
      const inc = await api.post('/api/incidents', { host_id: host.id, description: text.trim() })
      onDone(inc)
    } catch (e) { setError(e) }
  }
  return (
    <Modal title={`Новый инцидент: ${host.name}`} onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>Отмена</button><button className="btn btn-primary" onClick={save}>Зарегистрировать</button></>
    }>
      <Field label="Описание инцидента"><textarea className="input" value={text} onChange={(e) => setText(e.target.value)} maxLength={5000} autoFocus /></Field>
      <div style={{ marginTop: 12 }}><ErrorBox error={error} /></div>
    </Modal>
  )
}

export default function HostCard() {
  const { id } = useParams()
  const { can } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const { data: h, error, loading, reload } = useApi(`/api/hosts/${id}`, null, { refreshMs: 15000 })
  const [dialog, setDialog] = useState(null)
  const [checking, setChecking] = useState(false)
  const editor = can('admin', 'devops')

  if (loading && !h) return <Spinner />
  if (error && !h) return <ErrorBox error={error} />

  const checkNow = async () => {
    setChecking(true)
    try {
      const r = await api.post(`/api/hosts/${id}/check`)
      toast(r.status === 'UP' ? `Хост доступен, отклик ${fmtMs(r.response_ms)}` : `Хост недоступен: ${r.error}`, r.status === 'UP' ? 'ok' : 'error')
      reload(true)
    } catch (e) { toast(e.message, 'error') } finally { setChecking(false) }
  }

  const points = (h.recent_checks || []).map((c) => ({ t: c.checked_at, v: c.status === 'UP' ? c.response_ms : null, down: c.status === 'DOWN' }))
  const ups = (h.recent_checks || []).filter((c) => c.status === 'UP').length
  const uptime = h.recent_checks?.length ? ((ups / h.recent_checks.length) * 100).toFixed(1) : null

  return (
    <>
      <div className="page-head">
        <div>
          <Link to="/hosts" className="small">← Все серверы</Link>
          <div className="row" style={{ marginTop: 6 }}><h1>{h.name}</h1><StatusBadge status={h.status} /></div>
          <p><span className="mono">{h.ip_address}</span> · {h.project_name} · <EnvTag name={h.environment_name} /></p>
        </div>
        <div className="actions">
          {editor && <button className="btn" onClick={checkNow} disabled={checking}><Icon name="play" />{checking ? 'Проверка…' : 'Проверить сейчас'}</button>}
          {editor && !h.open_incident_id && <button className="btn" onClick={() => setDialog('incident')}><Icon name="alert" />Зафиксировать инцидент</button>}
          {editor && <Link className="btn" to={`/hosts/${id}/edit`}><Icon name="edit" />Изменить</Link>}
          {editor && <button className="btn btn-danger" onClick={() => setDialog('delete')}><Icon name="trash" />Удалить</button>}
        </div>
      </div>
      {h.open_incident_id && (
        <div className="alert alert-error" style={{ marginBottom: 16 }}>
          Открыт инцидент <Link to={`/incidents/${h.open_incident_id}`}>#{h.open_incident_id}</Link> с {fmtDate(h.open_incident_since)} ({fmtDuration((Date.now() - new Date(h.open_incident_since)) / 1000)}). {h.last_error}
        </div>
      )}
      <div className="grid grid-3" style={{ marginBottom: 16 }}>
        <div className="card card-pad">
          <h2 style={{ marginBottom: 14 }}>Характеристики</h2>
          <dl className="kv">
            <dt>Тип</dt><dd>{TYPE_TEXT[h.type]}</dd>
            <dt>CPU</dt><dd>{h.cpu} ядер</dd>
            <dt>RAM</dt><dd>{h.ram_gb} ГБ</dd>
            <dt>Накопитель</dt><dd>{h.storage_gb} ГБ</dd>
            <dt>Расположение</dt><dd>{h.location || '—'}</dd>
            <dt>Ответственный</dt><dd>{h.responsible_name || 'не назначен'}</dd>
            <dt>Изменён</dt><dd>{fmtDate(h.updated_at)}</dd>
          </dl>
        </div>
        <div className="card card-pad">
          <h2 style={{ marginBottom: 14 }}>Настройки проверки</h2>
          <dl className="kv">
            <dt>Состояние</dt><dd>{h.check_enabled ? 'включена' : <span className="faint">выключена</span>}</dd>
            <dt>Метод</dt><dd>{METHOD_TEXT[h.check_method] || '—'}</dd>
            {h.check_port && <><dt>Порт</dt><dd>{h.check_port}</dd></>}
            {h.check_url && <><dt>URL</dt><dd className="mono">{h.check_url}</dd></>}
            <dt>Интервал</dt><dd>{h.interval_seconds} с</dd>
            <dt>Таймаут</dt><dd>{h.timeout_seconds} с</dd>
            <dt>Последняя проверка</dt><dd>{fmtAgo(h.last_check_at)}</dd>
          </dl>
        </div>
        <div className="card card-pad">
          <h2 style={{ marginBottom: 14 }}>Показатели</h2>
          <dl className="kv">
            <dt>Последний отклик</dt><dd>{fmtMs(h.last_response_ms)}</dd>
            <dt>Uptime (100 проверок)</dt><dd>{uptime !== null ? `${uptime} %` : '—'}</dd>
            <dt>Инцидентов</dt><dd>{h.incidents?.length || 0}</dd>
            <dt>Последняя ошибка</dt><dd className="small">{h.last_error || '—'}</dd>
          </dl>
        </div>
      </div>
      <div className="card card-pad" style={{ marginBottom: 16 }}>
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
          <h2>Время отклика</h2><span className="small muted">последние 100 проверок · красным — недоступность</span>
        </div>
        <LineChart points={points} />
      </div>
      <div className="grid grid-2">
        <div className="card">
          <div className="card-head"><h2>История состояний</h2><Link className="small" to={`/checks?host_id=${id}`}>Все проверки</Link></div>
          <div className="card-pad" style={{ paddingTop: 4 }}>
            {h.transitions?.length ? (
              <ul className="timeline">
                {h.transitions.map((t, i) => (
                  <li key={i}><span className={`dot ${t.status}`} /><div><StatusBadge status={t.status} /> <span className="small muted">{fmtDate(t.checked_at, true)}</span>
                    {t.error_text && <div className="small faint">{t.error_text}</div>}</div></li>
                ))}
              </ul>
            ) : <Empty title="Проверок ещё не было" />}
          </div>
        </div>
        <div className="card">
          <div className="card-head"><h2>Инциденты хоста</h2></div>
          {h.incidents?.length ? (
            <div className="table-wrap"><table className="table"><tbody>
              {h.incidents.map((i) => (
                <tr key={i.id} className="clickable" onClick={() => navigate(`/incidents/${i.id}`)}>
                  <td>#{i.id}</td><td><span className={`tag ${i.status}`}>{i.status === 'open' ? 'открыт' : 'закрыт'}</span></td>
                  <td className="small">{fmtDate(i.opened_at)}</td><td className="small">{fmtDuration(i.duration_seconds)}</td>
                </tr>
              ))}
            </tbody></table></div>
          ) : <Empty icon="check" title="Инцидентов не было" />}
        </div>
      </div>
      {dialog === 'delete' && (
        <ConfirmDialog title="Удаление хоста" onClose={() => setDialog(null)}
          text={`Удалить хост «${h.name}» (${h.ip_address})? История проверок и инциденты хоста также будут удалены.`}
          onConfirm={async () => { await api.del(`/api/hosts/${id}`); toast('Хост удалён'); navigate('/hosts') }} />
      )}
      {dialog === 'incident' && <IncidentDialog host={h} onClose={() => setDialog(null)} onDone={(inc) => { toast(`Инцидент #${inc.id} зарегистрирован`); navigate(`/incidents/${inc.id}`) }} />}
    </>
  )
}
