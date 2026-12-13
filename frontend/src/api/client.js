import { getLang, t } from '../i18n'

const ACCESS_KEY = 'hm_access'
const REFRESH_KEY = 'hm_refresh'

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

export const tokens = {
  get access() { return localStorage.getItem(ACCESS_KEY) },
  get refresh() { return localStorage.getItem(REFRESH_KEY) },
  save(pair) {
    localStorage.setItem(ACCESS_KEY, pair.access_token)
    localStorage.setItem(REFRESH_KEY, pair.refresh_token)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const STATUS_MESSAGES = {
  0: 'Сервер недоступен. Проверьте подключение к сети.',
  401: 'Требуется вход в систему',
  403: 'Недостаточно прав для выполнения операции',
  404: 'Запрошенные данные не найдены',
  413: 'Файл слишком большой',
  429: 'Слишком много запросов, повторите позже',
  500: 'Внутренняя ошибка сервера',
  502: 'Сервер временно недоступен',
  503: 'Сервис временно недоступен',
}

let refreshing = null
const listeners = new Set()
export const onAuthLost = (fn) => { listeners.add(fn); return () => listeners.delete(fn) }

async function refreshTokens() {
  if (!tokens.refresh) return false
  if (!refreshing) {
    refreshing = fetch('/api/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept-Language': getLang() },
      body: JSON.stringify({ refresh_token: tokens.refresh }),
    })
      .then(async (r) => {
        if (!r.ok) return false
        tokens.save(await r.json())
        return true
      })
      .catch(() => false)
      .finally(() => { setTimeout(() => { refreshing = null }, 0) })
  }
  return refreshing
}

function toQuery(params) {
  if (!params) return ''
  const q = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') q.append(k, v)
  })
  const s = q.toString()
  return s ? `?${s}` : ''
}

async function parseError(res) {
  let detail = null
  try {
    const body = await res.json()
    detail = typeof body.detail === 'string' ? body.detail : null
  } catch { /* тело не JSON */ }
  return new ApiError(res.status, detail || t(STATUS_MESSAGES[res.status]) || t('Ошибка {status}', { status: res.status }))
}

export async function request(method, url, { body, params, raw = false, retry = true, form } = {}) {
  const headers = { 'Accept-Language': getLang() }
  if (tokens.access) headers.Authorization = `Bearer ${tokens.access}`
  let payload
  if (form) payload = form
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(url + toQuery(params), { method, headers, body: payload })
  } catch {
    throw new ApiError(0, t(STATUS_MESSAGES[0]))
  }
  if (res.status === 401 && retry && tokens.refresh && !url.includes('/auth/')) {
    if (await refreshTokens()) return request(method, url, { body, params, raw, retry: false, form })
    tokens.clear()
    listeners.forEach((fn) => fn())
  }
  if (!res.ok) throw await parseError(res)
  if (raw) return res
  if (res.status === 204) return null
  return res.json()
}

export const api = {
  get: (url, params) => request('GET', url, { params }),
  post: (url, body, params) => request('POST', url, { body, params }),
  put: (url, body) => request('PUT', url, { body }),
  patch: (url, body) => request('PATCH', url, { body }),
  del: (url) => request('DELETE', url),
  upload: (url, file, params) => {
    const form = new FormData()
    form.append('file', file)
    return request('POST', url, { form, params })
  },
  async download(url, params) {
    const res = await request('GET', url, { params, raw: true })
    const disposition = res.headers.get('Content-Disposition') || ''
    const match = disposition.match(/filename="([^"]+)"/)
    const blob = await res.blob()
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = match ? match[1] : 'export'
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  },
}
