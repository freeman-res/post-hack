// Моковые данные. Живут отдельно от компонентов и заменяются реальными запросами.
import type { Branch, Region, Role, User } from './types'

export const delay = (ms = 300) => new Promise((r) => setTimeout(r, ms))

// В реальном /auth/me нет full_name, поэтому в моках тоже только email и роль.
export const MOCK_USERS: Record<Role, User> = {
  admin: { id: 1, email: 'admin@demo.ru', role: 'admin' },
  regional_manager: { id: 2, email: 'region@demo.ru', role: 'regional_manager', region_id: 1 },
  branch_head: { id: 3, email: 'head@demo.ru', role: 'branch_head', branch_id: 1, region_id: 1 },
  employee: { id: 4, email: 'employee@demo.ru', role: 'employee', branch_id: 1, region_id: 1 },
  maintenance: { id: 5, email: 'maintenance@demo.ru', role: 'maintenance', region_id: 1 },
}

export const MOCK_REGIONS: Region[] = [
  { id: 1, name: 'Москва и область' },
  { id: 2, name: 'Санкт-Петербург и Ленобласть' },
  { id: 3, name: 'Республика Татарстан' },
  { id: 4, name: 'Новосибирская область' },
  { id: 5, name: 'Краснодарский край' },
]

// Как в backend: только region_id и branch_type_id, названия берутся из справочников.
export const MOCK_BRANCHES: Branch[] = Array.from({ length: 48 }, (_, i) => {
  const index = String(101000 + i * 37)
  return {
    id: i + 1,
    index,
    name: `ОПС ${index}`,
    city: 'г. Пример',
    address: `ул. Почтовая, д. ${i + 1}`,
    region_id: MOCK_REGIONS[i % 5].id,
    branch_type_id: (i % 4) + 1,
    area: 60 + ((i * 23) % 240),
    floors: 1 + (i % 3),
    is_archived: i % 17 === 16,
  }
})
