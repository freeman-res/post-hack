import { http, tokenStore } from './client'
import { isMock } from '@/config'
import { delay, MOCK_USERS } from './mock'
import type { Role, User } from './types'

export async function login(username: string, password: string): Promise<void> {
  if (isMock('auth')) {
    await delay(200)
    const user = Object.values(MOCK_USERS).find((u) => u.email === username.trim())
    if (!user) throw new Error('Неверный логин или пароль')
    tokenStore.set(`mock:${user.role}`)
    return
  }
  // Backend принимает вход только формой (OAuth2PasswordRequestForm): username = email.
  const body = new URLSearchParams({ username, password })
  const { data } = await http.post<{ access_token: string }>('/auth/login', body)
  tokenStore.set(data.access_token)
}

/** Быстрый вход под ролью, только в режиме моков (для проверки пяти ролей). */
export async function loginAsMockRole(role: Role): Promise<void> {
  await delay(100)
  tokenStore.set(`mock:${role}`)
}

export async function getMe(): Promise<User> {
  if (isMock('auth')) {
    await delay(100)
    const role = (tokenStore.get() ?? '').replace('mock:', '') as Role
    const user = MOCK_USERS[role]
    if (!user) throw new Error('Сессия недействительна')
    return user
  }
  const { data } = await http.get<User>('/auth/me')
  return data
}
