import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { ROLE_TITLES, useAuth } from '../hooks/useAuth'
import { useApi } from '../hooks/useApi'
import { LangSwitch, t } from '../i18n'
import Icon from './Icon'

const MENU = [
  { section: 'Мониторинг' },
  { to: '/', icon: 'dashboard', label: 'Дашборд', end: true },
  { to: '/statuses', icon: 'activity', label: 'Текущие статусы' },
  { to: '/incidents', icon: 'alert', label: 'Инциденты', badge: 'incidents' },
  { to: '/checks', icon: 'history', label: 'История проверок' },
  { to: '/reports', icon: 'chart', label: 'Отчёты' },
  { section: 'Инфраструктура' },
  { to: '/hosts', icon: 'server', label: 'Серверы' },
  { to: '/projects', icon: 'folder', label: 'Проекты и окружения' },
  { section: 'Работа' },
  { to: '/notifications', icon: 'bell', label: 'Уведомления' },
  { to: '/requests', icon: 'ticket', label: 'Заявки и токены', roles: ['support', 'admin'] },
  { section: 'Администрирование', roles: ['admin'] },
  { to: '/users', icon: 'users', label: 'Пользователи и роли', roles: ['admin'] },
  { to: '/audit', icon: 'log', label: 'Журнал действий', roles: ['admin'] },
]

function UserMenu() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  const initials = user.full_name.split(' ').slice(0, 2).map((s) => s[0]).join('')
  return (
    <div className="dropdown" ref={ref}>
      <button className="user-chip" onClick={() => setOpen(!open)}>
        <span className="avatar">{initials}</span>
        <span className="who"><b>{user.full_name}</b><br /><small>{t(ROLE_TITLES[user.role]) || user.role_title}</small></span>
      </button>
      {open && (
        <div className="dropdown-menu">
          <button onClick={() => { setOpen(false); navigate('/account') }}>{t('Профиль и пароль')}</button>
          <button onClick={async () => { await logout(); navigate('/start') }}>{t('Выйти')}</button>
        </div>
      )}
    </div>
  )
}

export default function Layout() {
  const { user, can } = useAuth()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const unread = useApi('/api/notifications/unread-count', null, { refreshMs: 15000 })
  const dash = useApi('/api/dashboard', null, { refreshMs: 30000 })

  useEffect(() => { setMenuOpen(false) }, [location.pathname])
  useEffect(() => { unread.reload(true) }, [location.pathname]) // eslint-disable-line react-hooks/exhaustive-deps

  const visible = MENU.filter((item) => !item.roles || can(...item.roles))
  const openIncidents = dash.data?.open_incidents || 0
  return (
    <div className="app">
      <aside className={`sidebar ${menuOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-logo"><Icon name="server" size={18} /></div>
          <div>HostMonitor<small>{t('учёт и контроль доступности')}</small></div>
        </div>
        <nav className="nav">
          {visible.map((item, i) => item.section
            ? <div key={i} className="nav-section">{t(item.section)}</div>
            : (
              <NavLink key={item.to} to={item.to} end={item.end}>
                <Icon name={item.icon} />{t(item.label)}
                {item.badge === 'incidents' && openIncidents > 0 && <span className="count">{openIncidents}</span>}
              </NavLink>
            ))}
        </nav>
        <div className="sidebar-foot">{t('Роль: {role}', { role: t(ROLE_TITLES[user.role]) || user.role_title })}</div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="btn btn-ghost btn-icon menu-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label={t('Меню')}>
            <Icon name="menu" />
          </button>
          <div className="spacer" />
          <LangSwitch />
          <NavLink to="/notifications" className="btn btn-ghost btn-icon bell" aria-label={t('Уведомления')} title={t('Уведомления')}>
            <Icon name="bell" />
            {unread.data?.unread > 0 && <span className="badge-count">{unread.data.unread > 99 ? '99+' : unread.data.unread}</span>}
          </NavLink>
          <UserMenu />
        </header>
        <main className="content">
          <Outlet context={{ refreshBadges: () => { unread.reload(true); dash.reload(true) } }} />
        </main>
      </div>
    </div>
  )
}