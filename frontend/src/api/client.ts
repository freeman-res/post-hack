import axios, { AxiosError } from 'axios'
import { message } from 'antd'
import { API_URL } from '@/config'

const TOKEN_KEY = 'pe_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export const AUTH_EXPIRED_EVENT = 'auth:expired'

export const http = axios.create({ baseURL: API_URL, timeout: 20000 })

http.interceptors.request.use((config) => {
  const token = tokenStore.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (r) => r,
  (error: AxiosError) => {
    const status = error.response?.status
    const isLogin = error.config?.url?.includes('/auth/login')
    if (status === 401 && !isLogin) {
      tokenStore.clear()
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT))
    } else if (status === 403) {
      message.error('Недостаточно прав для этого действия')
    }
    return Promise.reject(error)
  },
)

/** Человекочитаемый текст ошибки: detail из FastAPI (строка или список 422) либо запасной текст. */
export function errorMessage(e: unknown): string {
  if (axios.isAxiosError(e)) {
    if (!e.response) return 'Нет связи с сервером. Проверьте подключение и повторите.'
    const detail = (e.response.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((d: { loc?: unknown[]; msg?: string }) => `${d.loc?.slice(1).join('.') ?? ''}: ${d.msg ?? ''}`)
        .join('; ')
    }
    if (e.response.status === 404) return 'Не найдено'
    if (e.response.status === 409) return 'Конфликт данных: такая запись уже существует'
    if (e.response.status >= 500) {
      return `Сервер не ответил или вернул ошибку (код ${e.response.status}). Проверьте, что backend запущен, а адрес в .env (VITE_PROXY_TARGET) указан верно.`
    }
    return `Ошибка запроса (код ${e.response.status})`
  }
  return e instanceof Error ? e.message : 'Неизвестная ошибка'
}
