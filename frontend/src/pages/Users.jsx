import { useState } from 'react'
import { api } from '../api/client'
import Icon from '../components/Icon'
import { ConfirmDialog, Empty, ErrorBox, Field, Modal, Spinner, fmtDate, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'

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
    if (!user && !LOGIN_RE.test(form.login)) e.login = '3–50 символов: латиница, цифры, «.-_»'
    if (!EMAIL_RE.test(form.email)) e.email = 'Некорректный email'
    if (form.full_name.trim().length < 2) e.full_name = 'Укажите ФИО'
    if ((!user || form.password) && !strong(form.password)) e.password = 'Не короче 8 символов, буквы и цифры'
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
    <Modal title={user ? `Пользователь ${user.login}` : 'Новый пользователь'} onClose={onClose} wide footer={
      <><button className="btn" onClick={onClose}>Отмена</button><button className="btn btn-primary" onClick={save}>Сохранить</button></>
    }>
      <div className="form-grid">
        {!user && <Field label="Логин *" error={errors.login}><input className="input" value={form.login} onChange={(e) => set('login', e.target.value)} /></Field>}
        <Field label="Email *" error={errors.email}><input className="input" value={form.email} onChange={(e) => set('email', e.target.value)} /></Field>
        <Field label="ФИО *" error={errors.full_name}><input className="input" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} /></Field>
        <Field label="Роль">
          <select className="input" value={form.role} onChange={(e) => set('role', e.target.value)}>
            {roles.map((r) => <option key={r.name} value={r.name}>{r.title}</option>)}
          </select>
        </Field>
        <Field label={user ? 'Новый пароль (необязательно)' : 'Пароль *'} error={errors.password}>
          <input className="input" type="password" autoComplete="new-password" value={form.password} onChange={(e) => set('password', e.target.value)} />
        </Field>
        <Field label="Доступ к проектам" full hint={form.role === 'admin' ? 'Администратор видит все проекты' : 'Пользователь видит хосты только отмеченных проектов'}>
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
      toast(u.is_blocked ? 'Пользователь разблокирован' : 'Пользователь заблокирован')
      reload(true)
    } catch (e) { toast(e.message, 'error') }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Пользователи и роли</h1><p>Добавление, блокировка и удаление учётных записей, назначение ролей и доступа к проектам.</p></div>
        <button className="btn btn-primary" onClick={() => setDialog({ type: 'edit' })}><Icon name="plus" />Добавить пользователя</button>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      <div className="card">
        {loading && !data ? <Spinner /> : !data?.length ? <Empty icon="users" title="Пользователей нет" /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>Пользователь</th><th>Email</th><th>Роль</th><th>Проекты</th><th>Состояние</th><th>Создан</th><th /></tr></thead>
            <tbody>
              {data.map((u) => (
                <tr key={u.id}>
                  <td><b>{u.full_name}</b><div className="mono faint">{u.login}</div></td>
                  <td className="small">{u.email}</td>
                  <td><span className={`tag ${u.role === 'admin' ? 'accent' : ''}`}>{u.role_title}</span></td>
                  <td className="small">{u.role === 'admin' ? <span className="faint">все проекты</span> : u.project_ids.map((id) => projectName[id]).filter(Boolean).join(', ') || <span className="faint">нет</span>}</td>
                  <td>{u.is_blocked ? <span className="tag open">заблокирован</span> : <span className="tag closed">активен</span>}</td>
                  <td className="small nowrap">{fmtDate(u.created_at)}</td>
                  <td className="nowrap">
                    <button className="btn btn-sm" onClick={() => setDialog({ type: 'edit', user: u })}><Icon name="edit" />Изменить</button>{' '}
                    {u.id !== me.id && <button className="btn btn-sm" onClick={() => toggleBlock(u)}><Icon name="lock" />{u.is_blocked ? 'Разблокировать' : 'Заблокировать'}</button>}{' '}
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
          onClose={() => setDialog(null)} onDone={() => { setDialog(null); toast('Пользователь сохранён'); reload() }} />
      )}
      {dialog?.type === 'delete' && (
        <ConfirmDialog title="Удаление пользователя" onClose={() => setDialog(null)}
          text={`Удалить учётную запись ${dialog.user.login} (${dialog.user.full_name})? Его уведомления будут удалены, ответственность за хосты снята.`}
          onConfirm={async () => { await api.del(`/api/users/${dialog.user.id}`); toast('Пользователь удалён'); reload() }} />
      )}
    </>
  )
}
