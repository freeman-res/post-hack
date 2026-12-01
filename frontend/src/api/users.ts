import { http } from './client'
import { isMock } from '@/config'
import { delay, MOCK_USERS } from './mock'
import type { NewUser, User } from './types'

const mockList: User[] = Object.values(MOCK_USERS).map((u) => ({ ...u, is_active: true }))
let mockId = 100

/** GET /users: список (admin и regional_manager), limit до 100. Общего числа в ответе нет. */
export async function listUsers(): Promise<User[]> {
  if (isMock('auth')) {
    await delay()
    return [...mockList]
  }
  const { data } = await http.get<User[]>('/users', { params: { skip: 0, limit: 100 } })
  return data
}

export async function createUser(body: NewUser): Promise<User> {
  if (isMock('auth')) {
    await delay()
    if (mockList.some((u) => u.email === body.email)) throw new Error('Пользователь с таким email уже существует')
    const u: User = { id: mockId++, email: body.email, role: body.role, region_id: body.region_id ?? null, branch_id: body.branch_id ?? null, is_active: true }
    mockList.push(u)
    return u
  }
  const { data } = await http.post<User>('/users', body)
  return data
}

export async function setUserActive(id: number, isActive: boolean): Promise<User> {
  if (isMock('auth')) {
    await delay(150)
    const u = mockList.find((x) => x.id === id)
    if (!u) throw new Error('Пользователь не найден')
    u.is_active = isActive
    return u
  }
  const { data } = await http.patch<User>(`/users/${id}`, { is_active: isActive })
  return data
}
