import { useState } from 'react'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { ConfirmDialog, Empty, ErrorBox, Field, Modal, Spinner, fmtDate, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'

const REQ_STATUS = { new: 'новая', token_issued: 'токен сформирован', sent_to_admin: 'передана администратору', closed: 'закрыта', rejected: 'отклонена' }
const TOKEN_STATUS = { issued: 'сформирован', sent_to_admin: 'направлен администратору', active: 'активен', revoked: 'отозван' }
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function RequestDialog({ onClose, onDone }) {
  const [form, setForm] = useState({ author: '', contact_email: '', description: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const save = async () => {
    const e = {}
    if (form.author.trim().length < 2) e.author = 'Укажите автора заявки'
    if (form.contact_email && !EMAIL_RE.test(form.contact_email)) e.contact_email = 'Некорректный email'
    if (form.description.trim().length < 5) e.description = 'Опишите заявку (не менее 5 символов)'
    setErrors(e)
    if (Object.keys(e).length) return
    try {
      await api.post('/api/requests', { author: form.author.trim(), contact_email: form.contact_email || null, description: form.description.trim() })
      onDone()
    } catch (err) { setError(err) }
  }
  return (
    <Modal title="Принять заявку пользователя" onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>Отмена</button><button className="btn btn-primary" onClick={save}>Сохранить</button></>
    }>
      <div className="stack">
        <Field label="Автор (пользователь или подразделение) *" error={errors.author}><input className="input" value={form.author} maxLength={100} autoFocus onChange={(e) => setForm({ ...form, author: e.target.value })} /></Field>
        <Field label="Email для связи" error={errors.contact_email}><input className="input" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} /></Field>
        <Field label="Содержание заявки *" error={errors.description}><textarea className="input" value={form.description} maxLength={5000} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  )
}

export default function Requests() {
  const { can } = useAuth()
  const toast = useToast()
  const requests = useApi('/api/requests')
  const tokens = useApi('/api/tokens')
  const [dialog, setDialog] = useState(null)
  const [issued, setIssued] = useState(null)
  const admin = can('admin')
  const reloadAll = () => { requests.reload(true); tokens.reload(true) }
  const act = async (fn, message) => {
    try { await fn(); toast(message); reloadAll() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Заявки и токены</h1><p>Поддержка принимает заявку, формирует токен и направляет его администратору; администратор активирует или отзывает токен.</p></div>
        <button className="btn btn-primary" onClick={() => setDialog('request')}><Icon name="plus" />Принять заявку</button>
      </div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-head"><h2>Заявки пользователей</h2></div>
        <ErrorBox error={requests.error} onRetry={requests.reload} />
        {requests.loading && !requests.data ? <Spinner /> : !requests.data?.length ? <Empty icon="ticket" title="Заявок нет" /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>№</th><th>Автор</th><th>Содержание</th><th>Статус</th><th>Принял</th><th>Дата</th><th /></tr></thead>
            <tbody>
              {requests.data.map((r) => (
                <tr key={r.id}>
                  <td>#{r.id}</td>
                  <td><b>{r.author}</b><div className="small faint">{r.contact_email}</div></td>
                  <td className="small" style={{ maxWidth: 360 }}>{r.description}</td>
                  <td><span className="tag">{REQ_STATUS[r.status]}</span></td>
                  <td className="small">{r.accepted_by_name || '—'}</td>
                  <td className="small nowrap">{fmtDate(r.created_at)}</td>
                  <td className="nowrap">
                    {['new', 'token_issued'].includes(r.status) && (
                      <button className="btn btn-sm btn-primary" onClick={() => act(async () => setIssued(await api.post(`/api/requests/${r.id}/token`)), 'Токен сформирован')}>
                        <Icon name="key" />Сформировать токен
                      </button>
                    )}{' '}
                    {!['closed', 'rejected'].includes(r.status) && (
                      <>
                        <button className="btn btn-sm" onClick={() => act(() => api.post(`/api/requests/${r.id}/status`, { status: 'closed' }), 'Заявка закрыта')}>Закрыть</button>{' '}
                        {r.status === 'new' && <button className="btn btn-sm btn-ghost" onClick={() => act(() => api.post(`/api/requests/${r.id}/status`, { status: 'rejected' }), 'Заявка отклонена')}>Отклонить</button>}
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </div>
      <div className="card">
        <div className="card-head"><h2>Токены</h2><span className="small muted">в базе хранится только SHA-256 хеш токена</span></div>
        <ErrorBox error={tokens.error} onRetry={tokens.reload} />
        {tokens.loading && !tokens.data ? <Spinner /> : !tokens.data?.length ? <Empty icon="key" title="Токенов нет" /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>ID</th><th>Префикс</th><th>Заявка</th><th>Статус</th><th>Сформировал</th><th>Создан</th><th>Действует до</th><th /></tr></thead>
            <tbody>
              {tokens.data.map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td>
                  <td className="mono">{t.token_prefix}…</td>
                  <td className="small">{t.request_id ? `#${t.request_id} ${t.request_author || ''}` : '—'}</td>
                  <td><span className={`tag ${t.status === 'active' ? 'closed' : t.status === 'revoked' ? 'open' : ''}`}>{TOKEN_STATUS[t.status]}</span></td>
                  <td className="small">{t.created_by_name || '—'}</td>
                  <td className="small nowrap">{fmtDate(t.created_at)}</td>
                  <td className="small nowrap">{fmtDate(t.expires_at)}</td>
                  <td className="nowrap">
                    {t.status === 'issued' && <button className="btn btn-sm" onClick={() => act(() => api.post(`/api/tokens/${t.id}/send`), 'Токен направлен администратору')}><Icon name="send" />Направить администратору</button>}{' '}
                    {admin && t.status === 'sent_to_admin' && <button className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/api/tokens/${t.id}/receive`), 'Токен получен и активирован')}><Icon name="check" />Получить</button>}{' '}
                    {admin && t.status !== 'revoked' && <button className="btn btn-sm" onClick={() => act(() => api.post(`/api/tokens/${t.id}/revoke`), 'Токен отозван')}>Отозвать</button>}{' '}
                    {admin && <button className="btn btn-sm btn-ghost" onClick={() => setDialog({ type: 'delete', token: t })}><Icon name="trash" /></button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </div>
      {dialog === 'request' && <RequestDialog onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast('Заявка принята'); reloadAll() }} />}
      {dialog?.type === 'delete' && (
        <ConfirmDialog title="Удаление токена" onClose={() => setDialog(null)} text={`Удалить токен ${dialog.token.token_prefix}…? Доступ по нему прекратится.`}
          onConfirm={async () => { await api.del(`/api/tokens/${dialog.token.id}`); toast('Токен удалён'); reloadAll() }} />
      )}
      {issued && (
        <Modal title="Токен сформирован" onClose={() => setIssued(null)} footer={
          <>
            <button className="btn" onClick={() => { navigator.clipboard?.writeText(issued.token); toast('Скопировано') }}>Копировать</button>
            <button className="btn btn-primary" onClick={() => setIssued(null)}>Готово</button>
          </>
        }>
          <div className="alert alert-warn" style={{ marginBottom: 12 }}>Токен показывается один раз. В базе хранится только его хеш — восстановить значение будет невозможно.</div>
          <div className="token-box">{issued.token}</div>
          <p className="small muted">Следующий шаг — «Направить администратору». После активации администратором токен даёт доступ только на чтение к <code>GET /api/public/hosts</code> (заголовок <code>X-API-Token</code>).</p>
        </Modal>
      )}
    </>
  )
}
