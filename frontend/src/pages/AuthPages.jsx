import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import Icon from '../components/Icon'
import { ErrorBox, Field } from '../components/ui'
import { useAuth } from '../hooks/useAuth'

const DEMO = [['admin', 'Admin123!'], ['devops1', 'Devops123!'], ['devops2', 'Devops234!'], ['support1', 'Support123!']]
const LOGIN_RE = /^[A-Za-z0-9_.-]{3,50}$/
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function AuthShell({ children }) {
  return (
    <div className="auth-screen">
      <section className="auth-hero">
        <div className="row" style={{ fontWeight: 700, fontSize: 18, color: '#1e1b4b' }}>
          <span className="brand-logo" style={{ color: '#fff' }}><Icon name="server" size={18} /></span> HostMonitor
        </div>
        <div style={{ position: 'relative', zIndex: 1 }}>
          <h1>АИС учёта серверного оборудования</h1>
          <div className="line" />
          <p>Единый реестр серверов, виртуальных машин и контейнеров с автоматическим контролем доступности и уведомлением ответственных.</p>
        </div>
        <div className="auth-features">
          <div><Icon name="layers" size={20} /> Проекты и окружения dev / stage / prod</div>
          <div><Icon name="activity" size={20} /> Health Check: ICMP, TCP, HTTP</div>
          <div><Icon name="bell" size={20} /> Инциденты и уведомления в реальном времени</div>
        </div>
      </section>
      <section className="auth-panel"><div className="auth-box">{children}</div></section>
    </div>
  )
}

export function AuthStart() {
  const navigate = useNavigate()
  return (
    <AuthShell>
      <h2>С чего начнём?</h2>
      <p className="muted">Войдите, если у вас уже есть учётная запись, или создайте новую — администратор назначит вам роль и доступ к проектам.</p>
      <div className="choice">
        <button className="btn btn-primary" onClick={() => navigate('/signin')}>У меня есть аккаунт</button>
        <button className="btn" onClick={() => navigate('/signup')}>Создать новый аккаунт</button>
      </div>
    </AuthShell>
  )
}

export function SignIn() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ username: '', password: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (!form.username.trim()) errs.username = 'Введите логин или email'
    if (!form.password) errs.password = 'Введите пароль'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    try {
      await login(form.username.trim(), form.password)
      navigate(location.state?.from || '/', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <Link to="/start" className="small">← Назад</Link>
      <h2 style={{ marginTop: 14 }}>Вход в систему</h2>
      <p className="muted">Используйте логин или email и пароль.</p>
      <form className="stack" onSubmit={submit} noValidate>
        <Field label="Логин или email" error={errors.username}>
          <input className={`input ${errors.username ? 'invalid' : ''}`} autoFocus autoComplete="username"
            value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
        </Field>
        <Field label="Пароль" error={errors.password}>
          <input className={`input ${errors.password ? 'invalid' : ''}`} type="password" autoComplete="current-password"
            value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </Field>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Вход…' : 'Войти'}</button>
      </form>
      <p className="small muted">Нет аккаунта? <Link to="/signup">Зарегистрируйтесь</Link></p>
      <div className="demo-accounts">
        <b>Демо-аккаунты учебного стенда:</b><br />
        {DEMO.map(([u, p]) => (
          <span key={u}>
            <button type="button" onClick={() => setForm({ username: u, password: p })}>{u}</button> / <code>{p}</code>{'  '}
          </span>
        ))}
      </div>
    </AuthShell>
  )
}

export function SignUp() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ login: '', email: '', full_name: '', password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const validate = () => {
    const errs = {}
    if (!LOGIN_RE.test(form.login)) errs.login = 'От 3 до 50 символов: латиница, цифры, «.», «-», «_»'
    if (!EMAIL_RE.test(form.email)) errs.email = 'Некорректный email'
    if (form.full_name.trim().length < 2) errs.full_name = 'Укажите ФИО'
    if (form.password.length < 8 || !/\d/.test(form.password) || !/[A-Za-zА-Яа-я]/.test(form.password)) {
      errs.password = 'Не короче 8 символов, буквы и цифры'
    }
    if (form.password !== form.confirm) errs.confirm = 'Пароли не совпадают'
    return errs
  }

  const submit = async (e) => {
    e.preventDefault()
    const errs = validate()
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    try {
      const { confirm, ...data } = form // eslint-disable-line no-unused-vars
      await register({ ...data, full_name: data.full_name.trim() })
      navigate('/', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const input = (k, props = {}) => (
    <input className={`input ${errors[k] ? 'invalid' : ''}`} value={form[k]} onChange={set(k)} {...props} />
  )

  return (
    <AuthShell>
      <Link to="/start" className="small">← Назад</Link>
      <h2 style={{ marginTop: 14 }}>Создание аккаунта</h2>
      <p className="muted">Новая учётная запись получает роль «Специалист службы поддержки».</p>
      <form className="stack" onSubmit={submit} noValidate>
        <Field label="Логин" error={errors.login}>{input('login', { autoFocus: true, autoComplete: 'username' })}</Field>
        <Field label="Email" error={errors.email}>{input('email', { type: 'email', autoComplete: 'email' })}</Field>
        <Field label="ФИО" error={errors.full_name}>{input('full_name')}</Field>
        <Field label="Пароль" error={errors.password} hint="Не короче 8 символов, буквы и цифры">
          {input('password', { type: 'password', autoComplete: 'new-password' })}
        </Field>
        <Field label="Повторите пароль" error={errors.confirm}>{input('confirm', { type: 'password', autoComplete: 'new-password' })}</Field>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Создание…' : 'Создать аккаунт'}</button>
      </form>
      <p className="small muted">Уже есть аккаунт? <Link to="/signin">Войти</Link></p>
    </AuthShell>
  )
}
