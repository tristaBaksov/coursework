import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, onAuthLost, tokens } from '../api/client'

const AuthContext = createContext(null)

export const ROLE_TITLES = { admin: 'Администратор', devops: 'DevOps-инженер', support: 'Поддержка' }

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const loadProfile = useCallback(async () => {
    if (!tokens.access) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      setUser(await api.get('/api/auth/profile'))
    } catch {
      tokens.clear()
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadProfile() }, [loadProfile])
  useEffect(() => onAuthLost(() => setUser(null)), [])

  const login = async (username, password) => {
    tokens.save(await api.post('/api/auth/login', { username, password }))
    await loadProfile()
  }

  const register = async (data) => {
    tokens.save(await api.post('/api/auth/register', data))
    await loadProfile()
  }

  const logout = async () => {
    try { await api.post('/api/auth/logout', { refresh_token: tokens.refresh || '' }) } catch { /* выходим локально */ }
    tokens.clear()
    setUser(null)
  }

  const can = (...roles) => !!user && roles.includes(user.role)

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, can, reload: loadProfile }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
