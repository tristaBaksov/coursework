import { useState } from 'react'
import { api } from '../api/client'
import { ErrorBox, Field, useToast } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useApi } from '../hooks/useApi'

export default function Account() {
  const { user } = useAuth()
  const toast = useToast()
  const projects = useApi('/api/projects')
  const [form, setForm] = useState({ old_password: '', new_password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (!form.old_password) errs.old_password = 'Введите текущий пароль'
    if (form.new_password.length < 8 || !/\d/.test(form.new_password) || !/[A-Za-zА-Яа-я]/.test(form.new_password)) errs.new_password = 'Не короче 8 символов, буквы и цифры'
    if (form.new_password !== form.confirm) errs.confirm = 'Пароли не совпадают'
    setErrors(errs)
    if (Object.keys(errs).length) return
    try {
      await api.post('/api/auth/change-password', { old_password: form.old_password, new_password: form.new_password })
      toast('Пароль изменён')
      setForm({ old_password: '', new_password: '', confirm: '' })
      setError(null)
    } catch (err) { setError(err) }
  }

  return (
    <>
      <div className="page-head"><div><h1>Профиль</h1><p>Сведения об учётной записи и смена пароля.</p></div></div>
      <div className="grid grid-2">
        <div className="card card-pad">
          <h2 style={{ marginBottom: 14 }}>Учётная запись</h2>
          <dl className="kv">
            <dt>ФИО</dt><dd>{user.full_name}</dd>
            <dt>Логин</dt><dd className="mono">{user.login}</dd>
            <dt>Email</dt><dd>{user.email}</dd>
            <dt>Роль</dt><dd>{user.role_title}</dd>
            <dt>Проекты</dt><dd>{user.role === 'admin' ? 'все проекты' : (projects.data || []).map((p) => p.name).join(', ') || 'нет доступа'}</dd>
          </dl>
        </div>
        <form className="card card-pad stack" onSubmit={submit} noValidate>
          <h2>Смена пароля</h2>
          <Field label="Текущий пароль" error={errors.old_password}><input className="input" type="password" autoComplete="current-password" value={form.old_password} onChange={(e) => setForm({ ...form, old_password: e.target.value })} /></Field>
          <Field label="Новый пароль" error={errors.new_password}><input className="input" type="password" autoComplete="new-password" value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} /></Field>
          <Field label="Повторите пароль" error={errors.confirm}><input className="input" type="password" autoComplete="new-password" value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} /></Field>
          <ErrorBox error={error} />
          <div><button className="btn btn-primary">Изменить пароль</button></div>
        </form>
      </div>
    </>
  )
}
