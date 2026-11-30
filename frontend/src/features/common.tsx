import type { ReactNode } from 'react'
import { Alert, App } from 'antd'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import axios from 'axios'
import { errorMessage, http } from '@/api/client'
import { useAuth } from '@/auth/AuthContext'
import { isMock } from '@/config'

export type Kind = 'branch_types' | 'resource_types' | 'equipment_types' | 'work_types'
export type Periodicity = 'once' | 'daily' | 'weekly' | 'monthly'
export type TaskStatus = 'planned' | 'in_progress' | 'done' | 'cancelled'
export type EquipmentStatus = 'active' | 'repair' | 'reserve' | 'written_off'
export type FieldType = 'text' | 'number' | 'date' | 'boolean'

export interface DictItem {
  id: number
  name: string
  is_archived: boolean
  unit?: string | null
  description?: string | null
  default_periodicity?: Periodicity | null
}
export interface Contractor {
  id: number
  name: string
  contact_person: string | null
  phone: string | null
  email: string | null
  is_archived: boolean
}
export interface BranchRef { id: number; index: string; name: string; branch_type_id: number | null }
export interface Equipment {
  id: number
  branch_id: number
  equipment_type_id: number
  equipment_type_name: string
  name: string
  inventory_number: string | null
  install_date: string | null
  status: EquipmentStatus
  responsible_person: string | null
  next_maintenance_date: string | null
  is_archived: boolean
}
export interface Task {
  id: number
  branch_id: number
  branch_name: string
  work_type_id: number
  work_type_name: string
  equipment_id: number | null
  equipment_name: string | null
  meter_id: number | null
  title: string
  description: string | null
  planned_date: string
  status: TaskStatus
  is_overdue: boolean
  periodicity: Periodicity
  responsible_user_id: number | null
  contractor_id: number | null
  planned_cost: number | null
  actual_cost: number | null
  completed_date: string | null
  comment: string | null
}
export interface HistoryRow {
  id: number
  task_id: number
  old_status: TaskStatus | null
  new_status: TaskStatus
  changed_by_id: number | null
  comment: string | null
  changed_at: string
}

export const TASK_STATUS: Record<TaskStatus, { label: string; color: string }> = {
  planned: { label: 'Запланировано', color: 'blue' },
  in_progress: { label: 'В работе', color: 'gold' },
  done: { label: 'Выполнено', color: 'green' },
  cancelled: { label: 'Отменено', color: 'default' },
}
export const EQUIPMENT_STATUS: Record<EquipmentStatus, { label: string; color: string }> = {
  active: { label: 'В работе', color: 'green' },
  repair: { label: 'В ремонте', color: 'orange' },
  reserve: { label: 'Резерв', color: 'blue' },
  written_off: { label: 'Списано', color: 'default' },
}
export const PERIODICITY: Record<Periodicity, string> = {
  once: 'Разовая', daily: 'Ежедневно', weekly: 'Еженедельно', monthly: 'Ежемесячно',
}
export const toOptions = <T extends string>(map: Record<T, string | { label: string }>) =>
  (Object.keys(map) as T[]).map((value) => {
    const v = map[value]
    return { value, label: typeof v === 'string' ? v : v.label }
  })
export const named = (items: { id: number; name: string; is_archived?: boolean }[] = []) =>
  items.filter((i) => !i.is_archived).map((i) => ({ value: i.id, label: i.name }))

/** Права только для интерфейса; настоящая проверка на сервере. */
export function useRights() {
  const { user } = useAuth()
  const role = user?.role
  return {
    user,
    role,
    isAdmin: role === 'admin',
    canCreate: role === 'admin' || role === 'branch_head' || role === 'regional_manager',
    canEdit: role === 'admin' || role === 'branch_head',
    canChangeStatus: role === 'admin' || role === 'branch_head' || role === 'maintenance',
    isTechnician: role === 'maintenance',
    canListUsers: role === 'admin' || role === 'regional_manager',
  }
}

async function fetchPaged<T>(url: string): Promise<T[]> {
  const all: T[] = []
  for (let skip = 0; skip < 2000; skip += 100) {
    const { data } = await http.get<T[] | { items: T[] }>(url, { params: { skip, limit: 100 } })
    const page = Array.isArray(data) ? data : data.items
    all.push(...page)
    if (page.length < 100) break
  }
  return all
}

export const useBranches = () =>
  useQuery({ queryKey: ['f', 'branches'], queryFn: () => fetchPaged<BranchRef>('/branches'), staleTime: 60000 })

export const useDict = (kind: Kind, includeArchived = false) =>
  useQuery({
    queryKey: ['f', 'dict', kind, includeArchived],
    queryFn: async () =>
      (await http.get<DictItem[]>(`/dictionaries/${kind}`, { params: { include_archived: includeArchived } })).data,
  })

export const useContractors = (includeArchived = false) =>
  useQuery({
    queryKey: ['f', 'contractors', includeArchived],
    queryFn: async () =>
      (await http.get<Contractor[]>('/contractors', { params: { include_archived: includeArchived } })).data,
  })

/** Список пользователей доступен только админу и региональному менеджеру. */
export function useUsers() {
  const { canListUsers } = useRights()
  return useQuery({
    queryKey: ['f', 'users'],
    enabled: canListUsers,
    queryFn: () => fetchPaged<{ id: number; email: string; branch_id: number | null; is_active: boolean }>('/users'),
  })
}

export function apiError(e: unknown): string {
  if (axios.isAxiosError(e)) {
    const detail = (e.response?.data as { detail?: { fields?: Record<string, string> } } | undefined)?.detail
    if (detail && typeof detail === 'object' && detail.fields) {
      return Object.entries(detail.fields).map(([k, v]) => `${k}: ${v}`).join('; ')
    }
  }
  return errorMessage(e)
}

/** Запрос на изменение: сообщение об успехе или ошибке и обновление списков. */
export function useAction<V>(fn: (v: V) => Promise<unknown>, done?: () => void, success = 'Сохранено') {
  const client = useQueryClient()
  const { message } = App.useApp()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      message.success(success)
      client.invalidateQueries()
      done?.()
    },
    onError: (e) => message.error(apiError(e)),
  })
}

/** Эти разделы работают только с настоящим backend: токен моков он не примет. */
export function LiveOnly({ children }: { children: ReactNode }) {
  if (isMock('auth') || isMock('maintenance')) {
    return (
      <Alert
        type="info"
        showIcon
        message="Раздел работает с настоящим сервером"
        description="В frontend/.env поставьте VITE_MOCK_AUTH=false и VITE_MOCK_MAINTENANCE=false, затем перезапустите frontend."
      />
    )
  }
  return <>{children}</>
}
