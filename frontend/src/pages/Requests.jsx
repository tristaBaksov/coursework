import { useState } from 'react'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { ConfirmDialog, Empty, ErrorBox, Field, Modal, Spinner, fmtDate, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'
import { t } from '../i18n'

const REQ_STATUS = { new: 'новая', token_issued: 'токен сформирован', sent_to_admin: 'передана администратору', closed: 'закрыта', rejected: 'отклонена' }
const TOKEN_STATUS = { issued: 'сформирован', sent_to_admin: 'направлен администратору', active: 'активен', revoked: 'отозван' }
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function RequestDialog({ onClose, onDone }) {
  const [form, setForm] = useState({ author: '', contact_email: '', description: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const save = async () => {
    const e = {}
    if (form.author.trim().length < 2) e.author = t('Укажите автора заявки')
    if (form.contact_email && !EMAIL_RE.test(form.contact_email)) e.contact_email = t('Некорректный email')
    if (form.description.trim().length < 5) e.description = t('Опишите заявку (не менее 5 символов)')
    setErrors(e)
    if (Object.keys(e).length) return
    try {
      await api.post('/api/requests', { author: form.author.trim(), contact_email: form.contact_email || null, description: form.description.trim() })
      onDone()
    } catch (err) { setError(err) }
  }
  return (
    <Modal title={t('Принять заявку пользователя')} onClose={onClose} footer={
      <><button className="btn" onClick={onClose}>{t('Отмена')}</button><button className="btn btn-primary" onClick={save}>{t('Сохранить')}</button></>
    }>
      <div className="stack">
        <Field label={t('Автор (пользователь или подразделение) *')} error={errors.author}><input className="input" value={form.author} maxLength={100} autoFocus onChange={(e) => setForm({ ...form, author: e.target.value })} /></Field>
        <Field label={t('Email для связи')} error={errors.contact_email}><input className="input" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} /></Field>
        <Field label={t('Содержание заявки *')} error={errors.description}><textarea className="input" value={form.description} maxLength={5000} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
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
        <div><h1>{t('Заявки и токены')}</h1><p>{t('Поддержка принимает заявку, формирует токен и направляет его администратору; администратор активирует или отзывает токен.')}</p></div>
        <button className="btn btn-primary" onClick={() => setDialog('request')}><Icon name="plus" />{t('Принять заявку')}</button>
      </div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-head"><h2>{t('Заявки пользователей')}</h2></div>
        <ErrorBox error={requests.error} onRetry={requests.reload} />
        {requests.loading && !requests.data ? <Spinner /> : !requests.data?.length ? <Empty icon="ticket" title={t('Заявок нет')} /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>№</th><th>{t('Автор')}</th><th>{t('Содержание')}</th><th>{t('Статус')}</th><th>{t('Принял')}</th><th>{t('Дата')}</th><th /></tr></thead>
            <tbody>
              {requests.data.map((r) => (
                <tr key={r.id}>
                  <td>#{r.id}</td>
                  <td><b>{r.author}</b><div className="small faint">{r.contact_email}</div></td>
                  <td className="small" style={{ maxWidth: 360 }}>{r.description}</td>
                  <td><span className="tag">{t(REQ_STATUS[r.status])}</span></td>
                  <td className="small">{r.accepted_by_name || '—'}</td>
                  <td className="small nowrap">{fmtDate(r.created_at)}</td>
                  <td className="nowrap">
                    {['new', 'token_issued'].includes(r.status) && (
                      <button className="btn btn-sm btn-primary" onClick={() => act(async () => setIssued(await api.post(`/api/requests/${r.id}/token`)), t('Токен сформирован'))}>
                        <Icon name="key" />{t('Сформировать токен')}
                      </button>
                    )}{' '}
                    {!['closed', 'rejected'].includes(r.status) && (
                      <>
                        <button className="btn btn-sm" onClick={() => act(() => api.post(`/api/requests/${r.id}/status`, { status: 'closed' }), t('Заявка закрыта'))}>{t('Закрыть')}</button>{' '}
                        {r.status === 'new' && <button className="btn btn-sm btn-ghost" onClick={() => act(() => api.post(`/api/requests/${r.id}/status`, { status: 'rejected' }), t('Заявка отклонена'))}>{t('Отклонить')}</button>}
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
        <div className="card-head"><h2>{t('Токены')}</h2><span className="small muted">{t('в базе хранится только SHA-256 хеш токена')}</span></div>
        <ErrorBox error={tokens.error} onRetry={tokens.reload} />
        {tokens.loading && !tokens.data ? <Spinner /> : !tokens.data?.length ? <Empty icon="key" title={t('Токенов нет')} /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>ID</th><th>{t('Префикс')}</th><th>{t('Заявка')}</th><th>{t('Статус')}</th><th>{t('Сформировал')}</th><th>{t('Создан')}</th><th>{t('Действует до')}</th><th /></tr></thead>
            <tbody>
              {tokens.data.map((tk) => (
                <tr key={tk.id}>
                  <td>{tk.id}</td>
                  <td className="mono">{tk.token_prefix}…</td>
                  <td className="small">{tk.request_id ? `#${tk.request_id} ${tk.request_author || ''}` : '—'}</td>
                  <td><span className={`tag ${tk.status === 'active' ? 'closed' : tk.status === 'revoked' ? 'open' : ''}`}>{t(TOKEN_STATUS[tk.status])}</span></td>
                  <td className="small">{tk.created_by_name || '—'}</td>
                  <td className="small nowrap">{fmtDate(tk.created_at)}</td>
                  <td className="small nowrap">{fmtDate(tk.expires_at)}</td>
                  <td className="nowrap">
                    {tk.status === 'issued' && <button className="btn btn-sm" onClick={() => act(() => api.post(`/api/tokens/${tk.id}/send`), t('Токен направлен администратору'))}><Icon name="send" />{t('Направить администратору')}</button>}{' '}
                    {admin && tk.status === 'sent_to_admin' && <button className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/api/tokens/${tk.id}/receive`), t('Токен получен и активирован'))}><Icon name="check" />{t('Получить')}</button>}{' '}
                    {admin && tk.status !== 'revoked' && <button className="btn btn-sm" onClick={() => act(() => api.post(`/api/tokens/${tk.id}/revoke`), t('Токен отозван'))}>{t('Отозвать')}</button>}{' '}
                    {admin && <button className="btn btn-sm btn-ghost" onClick={() => setDialog({ type: 'delete', token: tk })}><Icon name="trash" /></button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </div>
      {dialog === 'request' && <RequestDialog onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast(t('Заявка принята')); reloadAll() }} />}
      {dialog?.type === 'delete' && (
        <ConfirmDialog title={t('Удаление токена')} onClose={() => setDialog(null)} text={t('Удалить токен {prefix}…? Доступ по нему прекратится.', { prefix: dialog.token.token_prefix })}
          onConfirm={async () => { await api.del(`/api/tokens/${dialog.token.id}`); toast(t('Токен удалён')); reloadAll() }} />
      )}
      {issued && (
        <Modal title={t('Токен сформирован')} onClose={() => setIssued(null)} footer={
          <>
            <button className="btn" onClick={() => { navigator.clipboard?.writeText(issued.token); toast(t('Скопировано')) }}>{t('Копировать')}</button>
            <button className="btn btn-primary" onClick={() => setIssued(null)}>{t('Готово')}</button>
          </>
        }>
          <div className="alert alert-warn" style={{ marginBottom: 12 }}>{t('Токен показывается один раз. В базе хранится только его хеш — восстановить значение будет невозможно.')}</div>
          <div className="token-box">{issued.token}</div>
          <p className="small muted">{t('Следующий шаг — «Направить администратору». После активации администратором токен даёт доступ только на чтение к')} <code>GET /api/public/hosts</code>{t(' (заголовок ')}<code>X-API-Token</code>).</p>
        </Modal>
      )}
    </>
  )
}