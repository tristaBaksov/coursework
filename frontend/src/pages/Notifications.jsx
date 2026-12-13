import { useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { Empty, ErrorBox, Spinner, fmtAgo, fmtDate, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'
import { t } from '../i18n'

const KIND = {
  incident_opened: ['alert', 'tone-down', 'Хост недоступен'],
  incident_closed: ['check', 'tone-up', 'Хост восстановлен'],
  info: ['bell', 'tone-accent', 'Сообщение'],
}

export default function Notifications() {
  const toast = useToast()
  const { can } = useAuth()
  const { refreshBadges } = useOutletContext()
  const [onlyUnread, setOnlyUnread] = useState(false)
  const [busy, setBusy] = useState(false)
  const { data, error, loading, reload } = useApi('/api/notifications', { only_unread: onlyUnread, limit: 100 }, { refreshMs: 15000 })
  const demo = useApi('/api/demo/probe')
  const editor = can('admin', 'devops')

  const markRead = async (n) => {
    if (n.is_read) return
    await api.post(`/api/notifications/${n.id}/read`)
    reload(true)
    refreshBadges()
  }
  const markAll = async () => {
    const r = await api.post('/api/notifications/read-all')
    toast(t('Отмечено прочитанными: {n}', { n: r.updated }))
    reload(true)
    refreshBadges()
  }
  const sendTest = async () => {
    setBusy(true)
    try {
      const r = await api.post('/api/notifications/test')
      toast(t('Тестовое уведомление отправлено ({email})', { email: r.email }), 'ok')
      reload(true)
      refreshBadges()
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  const toggleDemo = async () => {
    setBusy(true)
    try {
      const r = await api.post('/api/demo/probe/toggle')
      toast(r.up ? t('Демо-хост восстановлен (UP)') : t('Симулирован сбой демо-хоста (DOWN)'), r.up ? 'ok' : 'error')
      demo.reload(true)
      reload(true)
      refreshBadges()
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>{t('Уведомления')}</h1><p>{t('Оповещения об инцидентах и сообщения от коллег. Копии отправляются на email.')}</p></div>
        <div className="actions">
          <label className="checkbox"><input type="checkbox" checked={onlyUnread} onChange={(e) => setOnlyUnread(e.target.checked)} />{t('Только непрочитанные')}</label>
          <button className="btn" onClick={sendTest} disabled={busy}><Icon name="send" />{t('Тестовое уведомление')}</button>
          {editor && demo.data && (
            <button className={`btn ${demo.data.up ? 'btn-danger' : 'btn-primary'}`} onClick={toggleDemo} disabled={busy}>
              <Icon name={demo.data.up ? 'alert' : 'check'} />
              {demo.data.up ? t('Симулировать сбой') : t('Восстановить демо-хост')}
            </button>
          )}
          <button className="btn" onClick={markAll} disabled={!data?.unread}><Icon name="check" />{t('Прочитать все ({n})', { n: data?.unread || 0 })}</button>
        </div>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      <div className="card">
        {loading && !data ? <Spinner /> : !data?.items?.length ? <Empty icon="bell" title={t('Уведомлений нет')} /> : data.items.map((n) => {
          const [icon, tone, title] = KIND[n.kind] || KIND.info
          return (
            <div key={n.id} className={`notif ${n.is_read ? '' : 'unread'}`} onClick={() => markRead(n)}>
              <div className={`icon ${tone}`}><Icon name={icon} /></div>
              <div style={{ flex: 1 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <b>{t(title)}</b>
                  <span className="small faint" title={fmtDate(n.created_at, true)}>{fmtAgo(n.created_at)}</span>
                </div>
                <div>{n.message}</div>
                <div className="row small" style={{ marginTop: 4 }}>
                  {n.incident_id && <Link to={`/incidents/${n.incident_id}`}>{t('Инцидент #{id}', { id: n.incident_id })}</Link>}
                  {n.host_id && <Link to={`/hosts/${n.host_id}`}>{t('Карточка хоста')}</Link>}
                  {!n.is_read && <span className="tag accent">{t('новое')}</span>}
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </>
  )
}