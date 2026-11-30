import type { Role } from '@/api/types'

// Коды ролей совпадают с backend.
export const ROLE_LABELS: Record<Role, string> = {
  admin: 'Администратор',
  regional_manager: 'Региональный менеджер',
  branch_head: 'Руководитель отделения',
  employee: 'Сотрудник',
  maintenance: 'Эксплуатация',
}

export const ALL_ROLES: Role[] = ['admin', 'regional_manager', 'branch_head', 'employee', 'maintenance']

export const homePathFor = (role: Role): string => (role === 'employee' ? '/resources' : '/dashboard')
