import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import Icon from './Icon'
import { getLang, t } from '../i18n'

export const STATUS_TEXT = { UP: 'доступен', DOWN: 'недоступен', UNKNOWN: 'неизвестно' }
export const TYPE_TEXT = { physical: 'Физический сервер', virtual: 'Виртуальная машина', container: 'Контейнер' }
export const ENV_TEXT = { development: 'development', staging: 'staging', production: 'production' }
export const METHOD_TEXT = { icmp: 'ICMP ping', tcp: 'TCP', http: 'HTTP' }

export function StatusBadge({ status }) {
  const s = status || 'UNKNOWN'
  return <span className={`status ${s}`} title={s}>{t(STATUS_TEXT[s]) || s}</span>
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
      {onRetry && <button className="btn btn-sm" onClick={() => onRetry()}>{t('Повторить')}</button>}
    </div>
  )
}

export function Empty({ icon = 'layers', title, children }) {
  return (
    <div className="empty">
      <Icon name={icon} />
      <div style={{ fontWeight: 600, color: 'var(--text)' }}>{title ?? t('Нет данных')}</div>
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
          <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label={t('Закрыть')}><Icon name="x" /></button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}

export function ConfirmDialog({ title, text, confirmText, danger = true, onConfirm, onClose }) {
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
        <button className="btn" onClick={onClose} disabled={busy}>{t('Отмена')}</button>
        <button className={`btn ${danger ? 'btn-danger' : 'btn-primary'}`} onClick={run} disabled={busy}>
          {busy ? t('Выполняется…') : (confirmText ?? t('Удалить'))}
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
      <span>{t('Показано {a}–{b} из {c}', { a: Math.min(offset + 1, total), b: Math.min(offset + limit, total), c: total })}</span>
      <div className="row">
        <button className="btn btn-sm" disabled={page <= 1} onClick={() => onChange(offset - limit)}>{t('Назад')}</button>
        <span>{page} / {pages}</span>
        <button className="btn btn-sm" disabled={page >= pages} onClick={() => onChange(offset + limit)}>{t('Вперёд')}</button>
      </div>
    </div>
  )
}

export function fmtDate(value, withSeconds = false) {
  if (!value) return '—'
  const d = new Date(value)
  return d.toLocaleString(getLang() === 'en' ? 'en-GB' : 'ru-RU', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
    ...(withSeconds ? { second: '2-digit' } : {}),
  })
}

export function fmtAgo(value) {
  if (!value) return t('никогда')
  const sec = Math.round((Date.now() - new Date(value).getTime()) / 1000)
  if (sec < 60) return t('{n} с назад', { n: Math.max(sec, 0) })
  if (sec < 3600) return t('{n} мин назад', { n: Math.round(sec / 60) })
  if (sec < 86400) return t('{n} ч назад', { n: Math.round(sec / 3600) })
  return t('{n} дн назад', { n: Math.round(sec / 86400) })
}

export function fmtDuration(seconds) {
  if (seconds === null || seconds === undefined) return '—'
  const s = Math.round(Number(seconds))
  if (s < 60) return t('{n} с', { n: s })
  const m = Math.floor(s / 60)
  if (m < 60) return t('{n} мин', { n: m })
  const h = Math.floor(m / 60)
  if (h < 24) return t('{h} ч {m} мин', { h, m: m % 60 })
  return t('{d} дн {h} ч', { d: Math.floor(h / 24), h: h % 24 })
}

export const fmtMs = (v) => (v === null || v === undefined ? '—' : t('{v} мс', { v: Number(v).toFixed(v < 10 ? 2 : 0) }))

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