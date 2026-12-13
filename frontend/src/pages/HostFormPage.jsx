import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { ErrorBox, Field, Spinner, TYPE_TEXT, useToast } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { ROLE_TITLES } from '../hooks/useAuth'
import { t } from '../i18n'

const IPV4 = /^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$/
const IPV6 = /^[0-9a-fA-F:]+$/
const EMPTY = {
  name: '', ip_address: '', type: 'virtual', cpu: 2, ram_gb: 4, storage_gb: 50, project_id: '', environment_id: '',
  responsible_user_id: '', location: '',
  health_check: { method: 'icmp', interval_seconds: 60, timeout_seconds: 3, port: '', http_url: '', enabled: true },
}

function validate(f) {
  const e = {}
  if (!f.name.trim()) e.name = t('Укажите имя хоста')
  const ip = f.ip_address.trim()
  if (!(ip === 'localhost' || IPV4.test(ip) || (ip.includes(':') && IPV6.test(ip)))) e.ip_address = t('Некорректный IPv4/IPv6-адрес')
  if (!(f.cpu >= 1 && f.cpu <= 1024)) e.cpu = t('От 1 до 1024')
  if (!(f.ram_gb >= 1 && f.ram_gb <= 65536)) e.ram_gb = t('От 1 до 65536 ГБ')
  if (!(f.storage_gb >= 1 && f.storage_gb <= 1048576)) e.storage_gb = t('От 1 ГБ')
  if (!f.project_id) e.project_id = t('Выберите проект')
  if (!f.environment_id) e.environment_id = t('Выберите окружение')
  const hc = f.health_check
  if (!(hc.interval_seconds >= 10 && hc.interval_seconds <= 86400)) e.interval_seconds = t('От 10 до 86400 с')
  if (!(hc.timeout_seconds >= 1 && hc.timeout_seconds <= 60)) e.timeout_seconds = t('От 1 до 60 с')
  else if (Number(hc.timeout_seconds) >= Number(hc.interval_seconds)) e.timeout_seconds = t('Должен быть меньше интервала')
  if (hc.method === 'tcp' && !hc.port) e.port = t('Для TCP укажите порт')
  if (hc.port && !(hc.port >= 1 && hc.port <= 65535)) e.port = t('От 1 до 65535')
  if (hc.http_url && !/^https?:\/\//i.test(hc.http_url)) e.http_url = t('URL должен начинаться с http:// или https://')
  return e
}

export default function HostFormPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const projects = useApi('/api/projects')
  const envs = useApi('/api/environments')
  const users = useApi('/api/users')
  const [form, setForm] = useState(id ? null : EMPTY)
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!id) return
    api.get(`/api/hosts/${id}`).then((h) => setForm({
      name: h.name, ip_address: h.ip_address, type: h.type, cpu: h.cpu, ram_gb: h.ram_gb, storage_gb: h.storage_gb,
      project_id: h.project_id, environment_id: h.environment_id, responsible_user_id: h.responsible_user_id || '',
      location: h.location || '',
      health_check: {
        method: h.check_method || 'icmp', interval_seconds: h.interval_seconds || 60, timeout_seconds: h.timeout_seconds || 3,
        port: h.check_port || '', http_url: h.check_url || '', enabled: h.check_enabled,
      },
    })).catch(setError)
  }, [id])

  if (!form) return error ? <ErrorBox error={error} /> : <Spinner />

  const set = (k, v) => setForm({ ...form, [k]: v })
  const setHc = (k, v) => setForm({ ...form, health_check: { ...form.health_check, [k]: v } })
  const num = (v) => (v === '' ? '' : Number(v))
  const projectMembers = (users.data || []).filter((u) => !u.is_blocked && (u.role === 'admin' || u.project_ids.includes(Number(form.project_id))))

  const submit = async (e) => {
    e.preventDefault()
    const errs = validate(form)
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    const hc = form.health_check
    const body = {
      ...form, name: form.name.trim(), ip_address: form.ip_address.trim(),
      project_id: Number(form.project_id), environment_id: Number(form.environment_id),
      responsible_user_id: form.responsible_user_id ? Number(form.responsible_user_id) : null,
      location: form.location.trim() || null,
      health_check: { ...hc, port: hc.port ? Number(hc.port) : null, http_url: hc.http_url.trim() || null },
    }
    try {
      const saved = id ? await api.put(`/api/hosts/${id}`, body) : await api.post('/api/hosts', body)
      toast(id ? t('Изменения сохранены') : t('Хост добавлен'))
      navigate(`/hosts/${saved.id}`)
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  const input = (k, props = {}) => (
    <input className={`input ${errors[k] ? 'invalid' : ''}`} value={form[k]} onChange={(e) => set(k, props.type === 'number' ? num(e.target.value) : e.target.value)} {...props} />
  )

  return (
    <form onSubmit={submit} noValidate>
      <div className="page-head">
        <div>
          <Link to={id ? `/hosts/${id}` : '/hosts'} className="small">{t('← Назад')}</Link>
          <h1 style={{ marginTop: 6 }}>{id ? t('Редактирование: {name}', { name: form.name }) : t('Новый хост')}</h1>
        </div>
        <div className="actions">
          <button type="button" className="btn" onClick={() => navigate(-1)}>{t('Отмена')}</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? t('Сохранение…') : t('Сохранить')}</button>
        </div>
      </div>
      <ErrorBox error={error} />
      <div className="split" style={{ marginTop: error ? 12 : 0 }}>
        <div className="card card-pad">
          <h2 style={{ marginBottom: 16 }}>{t('Характеристики')}</h2>
          <div className="form-grid">
            <Field label={t('Имя хоста *')} error={errors.name}>{input('name', { maxLength: 100, placeholder: 'web-prod-01' })}</Field>
            <Field label={t('IP-адрес *')} error={errors.ip_address} hint={t('IPv4 или IPv6')}>{input('ip_address', { placeholder: '10.0.0.15' })}</Field>
            <Field label={t('Тип *')}>
              <select className="input" value={form.type} onChange={(e) => set('type', e.target.value)}>
                {Object.entries(TYPE_TEXT).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}
              </select>
            </Field>
            <Field label={t('Расположение')} hint={t('ЦОД, стойка, облачная зона')}>{input('location', { maxLength: 100 })}</Field>
            <Field label={t('CPU, ядер *')} error={errors.cpu}>{input('cpu', { type: 'number', min: 1 })}</Field>
            <Field label={t('RAM, ГБ *')} error={errors.ram_gb}>{input('ram_gb', { type: 'number', min: 1 })}</Field>
            <Field label={t('Накопитель (SSD/HDD), ГБ *')} error={errors.storage_gb}>{input('storage_gb', { type: 'number', min: 1 })}</Field>
            <div />
            <Field label={t('Проект *')} error={errors.project_id}>
              <select className={`input ${errors.project_id ? 'invalid' : ''}`} value={form.project_id} onChange={(e) => set('project_id', e.target.value)}>
                <option value="">{t('— выберите —')}</option>
                {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </Field>
            <Field label={t('Окружение *')} error={errors.environment_id}>
              <select className={`input ${errors.environment_id ? 'invalid' : ''}`} value={form.environment_id} onChange={(e) => set('environment_id', e.target.value)}>
                <option value="">{t('— выберите —')}</option>
                {(envs.data || []).map((x) => <option key={x.id} value={x.id}>{x.name} ({t(x.title)})</option>)}
              </select>
            </Field>
            <Field label={t('Ответственный')} full hint={t('Список: участники проекта и администраторы')}>
              <select className="input" value={form.responsible_user_id} onChange={(e) => set('responsible_user_id', e.target.value)}>
                <option value="">{t('— не назначен —')}</option>
                {projectMembers.map((u) => <option key={u.id} value={u.id}>{u.full_name} ({t(ROLE_TITLES[u.role]) || u.role_title})</option>)}
              </select>
            </Field>
          </div>
        </div>
        <div className="card card-pad">
          <h2 style={{ marginBottom: 16 }}>Health Check</h2>
          <div className="stack">
            <label className="checkbox"><input type="checkbox" checked={form.health_check.enabled} onChange={(e) => setHc('enabled', e.target.checked)} />{t('Проверка включена')}</label>
            <Field label={t('Метод')}>
              <select className="input" value={form.health_check.method} onChange={(e) => setHc('method', e.target.value)}>
                <option value="icmp">ICMP ping</option><option value="tcp">TCP connect</option><option value="http">{t('HTTP-запрос')}</option>
              </select>
            </Field>
            <div className="form-grid">
              <Field label={t('Интервал, с')} error={errors.interval_seconds}>
                <input className="input" type="number" value={form.health_check.interval_seconds} onChange={(e) => setHc('interval_seconds', num(e.target.value))} />
              </Field>
              <Field label={t('Таймаут, с')} error={errors.timeout_seconds}>
                <input className="input" type="number" value={form.health_check.timeout_seconds} onChange={(e) => setHc('timeout_seconds', num(e.target.value))} />
              </Field>
            </div>
            {form.health_check.method !== 'icmp' && (
              <Field label={form.health_check.method === 'tcp' ? t('Порт *') : t('Порт')} error={errors.port}>
                <input className="input" type="number" value={form.health_check.port} onChange={(e) => setHc('port', num(e.target.value))} />
              </Field>
            )}
            {form.health_check.method === 'http' && (
              <Field label="URL" error={errors.http_url} hint={t('Если пусто — http://IP[:порт]/')}>
                <input className="input" value={form.health_check.http_url} onChange={(e) => setHc('http_url', e.target.value)} placeholder="https://example.com/health" />
              </Field>
            )}
          </div>
        </div>
      </div>
    </form>
  )
}