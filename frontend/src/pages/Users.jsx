import { useState } from 'react'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { ConfirmDialog, Empty, ErrorBox, Field, Modal, Spinner, fmtDate, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { ROLE_TITLES, useAuth } from '../hooks/useAuth'
import { t } from '../i18n'

const LOGIN_RE = /^[A-Za-z0-9_.-]{3,50}$/
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const strong = (p) => p.length >= 8 && /\d/.test(p) && /[A-Za-zА-Яа-я]/.test(p)

function UserDialog({ user, roles, projects, onClose, onDone }) {
  const [form, setForm] = useState(user
    ? { email: user.email, full_name: user.full_name, role: user.role, project_ids: user.project_ids, password: '' }
    : { login: '', email: '', full_name: '', role: 'support', project_ids: [], password: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const set = (k, v) => setForm({ ...form, [k]: v })
  const toggleProject = (id) => set('project_ids', form.project_ids.includes(id) ? form.project_ids.filter((x) => x !== id) : [...form.project_ids, id])

  const save = async () => {
    const e = {}
    if (!user && !LOGIN_RE.test(form.login)) e.login = t('3–50 символов: латиница, цифры, «.-_»')
    if (!EMAIL_RE.test(form.email)) e.email = t('Некорректный email')
    if (form.full_name.trim().length < 2) e.full_name = t('Укажите ФИО')
    if ((!user || form.password) && !strong(form.password)) e.password = t('Не короче 8 символов, буквы и цифры')
    setErrors(e)
    if (Object.keys(e).length) return
    try {
      if (user) {
        await api.patch(`/api/users/${user.id}`, { email: form.email, full_name: form.full_name.trim(), role: form.role, project_ids: form.project_ids })
        if (form.password) await api.post(`/api/users/${user.id}/password`, { new_password: form.password })
      } else {
        await api.post('/api/users', { ...form, full_name: form.full_name.trim() })
      }
      onDone()
    } catch (err) { setError(err) }
  }

  return (
    <Modal title={user ? t('Пользователь {login}', { login: user.login }) : t('Новый пользователь')} onClose={onClose} wide footer={
      <><button className="btn" onClick={onClose}>{t('Отмена')}</button><button className="btn btn-primary" onClick={save}>{t('Сохранить')}</button></>
    }>
      <div className="form-grid">
        {!user && <Field label={t('Логин *')} error={errors.login}><input className="input" value={form.login} onChange={(e) => set('login', e.target.value)} /></Field>}
        <Field label={t('Email *')} error={errors.email}><input className="input" value={form.email} onChange={(e) => set('email', e.target.value)} /></Field>
        <Field label={t('ФИО *')} error={errors.full_name}><input className="input" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} /></Field>
        <Field label={t('Роль')}>
          <select className="input" value={form.role} onChange={(e) => set('role', e.target.value)}>
            {roles.map((r) => <option key={r.name} value={r.name}>{t(ROLE_TITLES[r.name]) || r.title}</option>)}
          </select>
        </Field>
        <Field label={user ? t('Новый пароль (необязательно)') : t('Пароль *')} error={errors.password}>
          <input className="input" type="password" autoComplete="new-password" value={form.password} onChange={(e) => set('password', e.target.value)} />
        </Field>
        <Field label={t('Доступ к проектам')} full hint={form.role === 'admin' ? t('Администратор видит все проекты') : t('Пользователь видит хосты только отмеченных проектов')}>
          <div className="row">
            {projects.map((p) => (
              <label key={p.id} className="checkbox tag" style={{ padding: '6px 10px' }}>
                <input type="checkbox" checked={form.project_ids.includes(p.id)} onChange={() => toggleProject(p.id)} />{p.name}
              </label>
            ))}
          </div>
        </Field>
      </div>
      <div style={{ marginTop: 12 }}><ErrorBox error={error} /></div>
    </Modal>
  )
}

export default function Users() {
  const { user: me } = useAuth()
  const toast = useToast()
  const { data, error, loading, reload } = useApi('/api/users')
  const roles = useApi('/api/users/roles')
  const projects = useApi('/api/projects')
  const [dialog, setDialog] = useState(null)
  const projectName = Object.fromEntries((projects.data || []).map((p) => [p.id, p.name]))

  const toggleBlock = async (u) => {
    try {
      await api.patch(`/api/users/${u.id}`, { is_blocked: !u.is_blocked })
      toast(u.is_blocked ? t('Пользователь разблокирован') : t('Пользователь заблокирован'))
      reload(true)
    } catch (e) { toast(e.message, 'error') }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>{t('Пользователи и роли')}</h1><p>{t('Добавление, блокировка и удаление учётных записей, назначение ролей и доступа к проектам.')}</p></div>
        <button className="btn btn-primary" onClick={() => setDialog({ type: 'edit' })}><Icon name="plus" />{t('Добавить пользователя')}</button>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      <div className="card">
        {loading && !data ? <Spinner /> : !data?.length ? <Empty icon="users" title={t('Пользователей нет')} /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>{t('Пользователь')}</th><th>Email</th><th>{t('Роль')}</th><th>{t('Проекты')}</th><th>{t('Состояние')}</th><th>{t('Создан')}</th><th /></tr></thead>
            <tbody>
              {data.map((u) => (
                <tr key={u.id}>
                  <td><b>{u.full_name}</b><div className="mono faint">{u.login}</div></td>
                  <td className="small">{u.email}</td>
                  <td><span className={`tag ${u.role === 'admin' ? 'accent' : ''}`}>{t(ROLE_TITLES[u.role]) || u.role_title}</span></td>
                  <td className="small">{u.role === 'admin' ? <span className="faint">{t('все проекты')}</span> : u.project_ids.map((id) => projectName[id]).filter(Boolean).join(', ') || <span className="faint">{t('нет')}</span>}</td>
                  <td>{u.is_blocked ? <span className="tag open">{t('заблокирован')}</span> : <span className="tag closed">{t('активен')}</span>}</td>
                  <td className="small nowrap">{fmtDate(u.created_at)}</td>
                  <td className="nowrap">
                    <button className="btn btn-sm" onClick={() => setDialog({ type: 'edit', user: u })}><Icon name="edit" />{t('Изменить')}</button>{' '}
                    {u.id !== me.id && <button className="btn btn-sm" onClick={() => toggleBlock(u)}><Icon name="lock" />{u.is_blocked ? t('Разблокировать') : t('Заблокировать')}</button>}{' '}
                    {u.id !== me.id && <button className="btn btn-sm btn-ghost" onClick={() => setDialog({ type: 'delete', user: u })}><Icon name="trash" /></button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </div>
      {dialog?.type === 'edit' && (
        <UserDialog user={dialog.user} roles={roles.data || []} projects={projects.data || []}
          onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast(t('Пользователь сохранён')); reload() }} />
      )}
      {dialog?.type === 'delete' && (
        <ConfirmDialog title={t('Удаление пользователя')} onClose={() => setDialog(null)}
          text={t('Удалить учётную запись {login} ({name})? Его уведомления будут удалены, ответственность за хосты снята.', { login: dialog.user.login, name: dialog.user.full_name })}
          onConfirm={async () => { await api.del(`/api/users/${dialog.user.id}`); toast(t('Пользователь удалён')); reload() }} />
      )}
    </>
  )
}