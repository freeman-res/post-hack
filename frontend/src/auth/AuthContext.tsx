import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { message } from 'antd'
import { AUTH_EXPIRED_EVENT, tokenStore } from '@/api/client'
import { getMe, login as apiLogin, loginAsMockRole } from '@/api/auth'
import type { Role, User } from '@/api/types'

interface AuthState {
  user: User | null
  loading: boolean
  login: (username: string, password: string) => Promise<void>
  loginAs: (role: Role) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState<boolean>(!!tokenStore.get())

  // Восстановление сессии при загрузке страницы
  useEffect(() => {
    if (!tokenStore.get()) return
    getMe()
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [])

  // Просроченная сессия (401 из API-клиента)
  useEffect(() => {
    const onExpired = () => {
      setUser(null)
      message.warning('Сессия истекла. Войдите снова.')
    }
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired)
  }, [])

  const login = useCallback(async (username: string, password: string) => {
    await apiLogin(username, password)
    setUser(await getMe())
  }, [])

  const loginAs = useCallback(async (role: Role) => {
    await loginAsMockRole(role)
    setUser(await getMe())
  }, [])

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, loading, login, loginAs, logout }), [user, loading, login, loginAs, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth должен использоваться внутри AuthProvider')
  return ctx
}
