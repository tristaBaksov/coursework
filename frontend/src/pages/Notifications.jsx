import { useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { Empty, ErrorBox, Spinner, fmtAgo, fmtDate, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'

const KIND = {
  incident_opened: ['alert', 'tone-down', 'Хост недоступен'],
  incident_closed: ['check', 'tone-up', 'Хост восстановлен'],
  info: ['bell', 'tone-accent', 'Сообщение'],
}

export default function Notifications() {
  const toast = useToast()
  const { refreshBadges } = useOutletContext()
  const [onlyUnread, setOnlyUnread] = useState(false)
  const { data, error, loading, reload } = useApi('/api/notifications', { only_unread: onlyUnread, limit: 100 }, { refreshMs: 15000 })

  const markRead = async (n) => {
    if (n.is_read) return
    await api.post(`/api/notifications/${n.id}/read`)
    reload(true)
    refreshBadges()
  }
  const markAll = async () => {
    const r = await api.post('/api/notifications/read-all')
    toast(`Отмечено прочитанными: ${r.updated}`)
    reload(true)
    refreshBadges()
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Уведомления</h1><p>Оповещения об инцидентах и сообщения от коллег. Копии отправляются на email.</p></div>
        <div className="actions">
          <label className="checkbox"><input type="checkbox" checked={onlyUnread} onChange={(e) => setOnlyUnread(e.target.checked)} />Только непрочитанные</label>
          <button className="btn" onClick={markAll} disabled={!data?.unread}><Icon name="check" />Прочитать все ({data?.unread || 0})</button>
        </div>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      <div className="card">
        {loading && !data ? <Spinner /> : !data?.items?.length ? <Empty icon="bell" title="Уведомлений нет" /> : data.items.map((n) => {
          const [icon, tone, title] = KIND[n.kind] || KIND.info
          return (
            <div key={n.id} className={`notif ${n.is_read ? '' : 'unread'}`} onClick={() => markRead(n)}>
              <div className={`icon ${tone}`}><Icon name={icon} /></div>
              <div style={{ flex: 1 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <b>{title}</b>
                  <span className="small faint" title={fmtDate(n.created_at, true)}>{fmtAgo(n.created_at)}</span>
                </div>
                <div>{n.message}</div>
                <div className="row small" style={{ marginTop: 4 }}>
                  {n.incident_id && <Link to={`/incidents/${n.incident_id}`}>Инцидент #{n.incident_id}</Link>}
                  {n.host_id && <Link to={`/hosts/${n.host_id}`}>Карточка хоста</Link>}
                  {!n.is_read && <span className="tag accent">новое</span>}
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </>
  )
}
