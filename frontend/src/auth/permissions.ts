import type { Role } from '@/api/types'

// Только UX: какие кнопки показывать. Реальные права проверяет backend.
export const canAddReading = (r?: Role) => r === 'employee' || r === 'branch_head' || r === 'admin'
export const canAddMeter = (r?: Role) => r === 'branch_head' || r === 'admin'

// Создание и архивирование отделений, редактирование: сверить с правами в backend.
export const canCreateBranch = (r?: Role) => r === 'admin'
export const canArchiveBranch = (r?: Role) => r === 'admin'
export const canEditBranch = (r?: Role) => r === 'admin' || r === 'branch_head' || r === 'regional_manager'

// Тарифы, посещаемость, импорт: сверить с правами в backend.
export const canViewTariffs = (r?: Role) => r === 'admin' || r === 'regional_manager' || r === 'branch_head'
export const canManageTariffs = (r?: Role) => r === 'admin'
export const canEnterAttendance = (r?: Role) => r === 'admin' || r === 'branch_head'
export const canImport = (r?: Role) => r === 'admin' || r === 'branch_head' || r === 'regional_manager'
