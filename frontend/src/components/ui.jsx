import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import Icon from './Icon'

export const STATUS_TEXT = { UP: 'доступен', DOWN: 'недоступен', UNKNOWN: 'неизвестно' }
export const TYPE_TEXT = { physical: 'Физический сервер', virtual: 'Виртуальная машина', container: 'Контейнер' }
export const ENV_TEXT = { development: 'development', staging: 'staging', production: 'production' }
export const METHOD_TEXT = { icmp: 'ICMP ping', tcp: 'TCP', http: 'HTTP' }

export function StatusBadge({ status }) {
  const s = status || 'UNKNOWN'
  return <span className={`status ${s}`} title={s}>{STATUS_TEXT[s] || s}</span>
}

export function EnvTag({ name }) {
  return <span className={`tag ${name}`}>{ENV_TEXT[name] || name}</span>
}

export function Spinner() {
  return <div className="center"><div className="spinner" /></div>
}

export function ErrorBox({ error, onRetry }) {
  if (!error) return null
  return (
    <div className="alert alert-error row" style={{ justifyContent: 'space-between' }}>
      <span>{error.message || String(error)}</span>
      {onRetry && <button className="btn btn-sm" onClick={() => onRetry()}>Повторить</button>}
    </div>
  )
}

export function Empty({ icon = 'layers', title = 'Нет данных', children }) {
  return (
    <div className="empty">
      <Icon name={icon} />
      <div style={{ fontWeight: 600, color: 'var(--text)' }}>{title}</div>
      {children && <div className="small" style={{ marginTop: 4 }}>{children}</div>}
    </div>
  )
}

export function Modal({ title, onClose, children, footer, wide }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Закрыть"><Icon name="x" /></button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}

export function ConfirmDialog({ title, text, confirmText = 'Удалить', danger = true, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const run = async () => {
    setBusy(true)
    setError(null)
    try {
      await onConfirm()
      onClose()
    } catch (e) {
      setError(e)
      setBusy(false)
    }
  }
  return (
    <Modal title={title} onClose={onClose} footer={
      <>
        <button className="btn" onClick={onClose} disabled={busy}>Отмена</button>
        <button className={`btn ${danger ? 'btn-danger' : 'btn-primary'}`} onClick={run} disabled={busy}>
          {busy ? 'Выполняется…' : confirmText}
        </button>
      </>
    }>
      <p style={{ marginTop: 0 }}>{text}</p>
      <ErrorBox error={error} />
    </Modal>
  )
}

export function Field({ label, error, hint, children, full }) {
  return (
    <div className={`field ${full ? 'full' : ''}`}>
      {label && <label>{label}</label>}
      {children}
      {error ? <span className="err">{error}</span> : hint && <span className="hint">{hint}</span>}
    </div>
  )
}

export function Pagination({ total, limit, offset, onChange }) {
  if (!total) return null
  const page = Math.floor(offset / limit) + 1
  const pages = Math.max(1, Math.ceil(total / limit))
  return (
    <div className="pagination">
      <span>Показано {Math.min(offset + 1, total)}–{Math.min(offset + limit, total)} из {total}</span>
      <div className="row">
        <button className="btn btn-sm" disabled={page <= 1} onClick={() => onChange(offset - limit)}>Назад</button>
        <span>{page} / {pages}</span>
        <button className="btn btn-sm" disabled={page >= pages} onClick={() => onChange(offset + limit)}>Вперёд</button>
      </div>
    </div>
  )
}

export function fmtDate(value, withSeconds = false) {
  if (!value) return '—'
  const d = new Date(value)
  return d.toLocaleString('ru-RU', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
    ...(withSeconds ? { second: '2-digit' } : {}),
  })
}

export function fmtAgo(value) {
  if (!value) return 'никогда'
  const sec = Math.round((Date.now() - new Date(value).getTime()) / 1000)
  if (sec < 60) return `${Math.max(sec, 0)} с назад`
  if (sec < 3600) return `${Math.round(sec / 60)} мин назад`
  if (sec < 86400) return `${Math.round(sec / 3600)} ч назад`
  return `${Math.round(sec / 86400)} дн назад`
}

export function fmtDuration(seconds) {
  if (seconds === null || seconds === undefined) return '—'
  const s = Math.round(Number(seconds))
  if (s < 60) return `${s} с`
  const m = Math.floor(s / 60)
  if (m < 60) return `${m} мин`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h} ч ${m % 60} мин`
  return `${Math.floor(h / 24)} дн ${h % 24} ч`
}

export const fmtMs = (v) => (v === null || v === undefined ? '—' : `${Number(v).toFixed(v < 10 ? 2 : 0)} мс`)

/* ---------- Всплывающие сообщения ---------- */
const ToastContext = createContext(() => {})

export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((text, kind = 'ok') => {
    const id = Math.random()
    setItems((list) => [...list, { id, text, kind }])
    setTimeout(() => setItems((list) => list.filter((t) => t.id !== id)), 4500)
  }, [])
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="toasts" role="status">
        {items.map((t) => <div key={t.id} className={`toast ${t.kind}`}>{t.text}</div>)}
      </div>
    </ToastContext.Provider>
  )
}

export const useToast = () => useContext(ToastContext)
