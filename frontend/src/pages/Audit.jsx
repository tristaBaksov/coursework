import { useState } from 'react'
import { Empty, ErrorBox, Pagination, Spinner, fmtDate } from '../components/ui'
import { useApi, useDebounced } from '../hooks/useApi'
import { t } from '../i18n'

const LIMIT = 50
const ENTITIES = { auth: 'Вход', user: 'Пользователь', project: 'Проект', host: 'Хост', incident: 'Инцидент', request: 'Заявка', token: 'Токен', system: 'Система' }
const ACTIONS = {
  login: 'вход', login_failed: 'неудачный вход', login_blocked: 'вход заблокированного', logout: 'выход', register: 'регистрация',
  create: 'создание', update: 'изменение', delete: 'удаление', set_members: 'доступ к проекту', health_settings: 'настройки проверки',
  bulk_environment: 'перенос в окружение', bulk_delete: 'групповое удаление', import: 'импорт CSV', close: 'закрытие',
  notify: 'уведомление', issue: 'выпуск', send_to_admin: 'передача администратору', receive: 'получение', revoke: 'отзыв',
  change_password: 'смена пароля', reset_password: 'сброс пароля', set_status: 'смена статуса', seed: 'тестовые данные',
}

export default function Audit() {
  const [entity, setEntity] = useState('')
  const [action, setAction] = useState('')
  const [offset, setOffset] = useState(0)
  const debouncedAction = useDebounced(action)
  const { data, error, loading, reload } = useApi('/api/audit', { entity: entity || undefined, action: debouncedAction || undefined, limit: LIMIT, offset })
  return (
    <>
      <div className="page-head"><div><h1>{t('Журнал действий')}</h1><p>{t('Действия пользователей и системные события.')}</p></div></div>
      <div className="card">
        <div className="toolbar">
          <select className="input" value={entity} onChange={(e) => { setEntity(e.target.value); setOffset(0) }}>
            <option value="">{t('Все объекты')}</option>
            {Object.entries(ENTITIES).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}
          </select>
          <input className="input" placeholder={t('Действие (например, login)')} value={action} maxLength={50} onChange={(e) => { setAction(e.target.value); setOffset(0) }} />
        </div>
        <ErrorBox error={error} onRetry={reload} />
        {loading && !data ? <Spinner /> : !data?.items?.length ? <Empty icon="log" title={t('Записей нет')} /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>{t('Время')}</th><th>{t('Пользователь')}</th><th>{t('Действие')}</th><th>{t('Объект')}</th><th>{t('Детали')}</th><th>IP</th></tr></thead>
            <tbody>
              {data.items.map((a) => (
                <tr key={a.id}>
                  <td className="small nowrap">{fmtDate(a.created_at, true)}</td>
                  <td className="small">{a.user_name || <span className="faint">{t('система')}</span>}<div className="mono faint">{a.user_login}</div></td>
                  <td><span className={`tag ${a.action === 'login_failed' ? 'open' : ''}`}>{t(ACTIONS[a.action]) || a.action}</span></td>
                  <td className="small">{t(ENTITIES[a.entity]) || a.entity}{a.entity_id ? ` #${a.entity_id}` : ''}</td>
                  <td className="mono small" style={{ maxWidth: 380, wordBreak: 'break-all' }}>{a.details ? JSON.stringify(a.details) : ''}</td>
                  <td className="mono small">{a.ip_address || ''}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
        <Pagination total={data?.total} limit={LIMIT} offset={offset} onChange={setOffset} />
      </div>
    </>
  )
}