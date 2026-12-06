import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'

/** Загрузка данных с повторным запросом при изменении параметров и опциональным автообновлением. */
export function useApi(url, params, { refreshMs = 0, enabled = true } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(enabled)
  const key = JSON.stringify(params || {})
  const seq = useRef(0)

  const load = useCallback(async (silent = false) => {
    if (!enabled || !url) return
    const id = ++seq.current
    if (!silent) setLoading(true)
    try {
      const result = await api.get(url, params)
      if (id === seq.current) {
        setData(result)
        setError(null)
      }
    } catch (e) {
      if (id === seq.current) setError(e)
    } finally {
      if (id === seq.current) setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url, key, enabled])

  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (!refreshMs) return undefined
    const timer = setInterval(() => load(true), refreshMs)
    return () => clearInterval(timer)
  }, [load, refreshMs])

  return { data, error, loading, reload: load, setData }
}

export function useDebounced(value, delay = 300) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return debounced
}
