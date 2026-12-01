// Типы собраны по docs/api_contract.md и общему плану. Если Swagger Арины/тимлида
// отличается от этих полей, правим только этот файл и сервисы в src/api.

export type Role = 'admin' | 'regional_manager' | 'branch_head' | 'employee' | 'maintenance'

export interface User {
  id: number
  email: string
  full_name?: string | null // в /auth/me его нет: в интерфейсе показываем email
  role: Role
  region_id?: number | null
  branch_id?: number | null
  is_active?: boolean
}

export interface Paginated<T> {
  items: T[]
  total: number
}

export interface Region {
  id: number
  name: string
}

export interface Branch {
  id: number
  index: string
  name: string
  city?: string
  address: string
  region_id: number // названия региона и типа в ответе нет: берём из справочников
  branch_type_id?: number | null
  area?: number | null
  floors?: number | null
  work_hours?: string | null
  responsible_person?: string | null
  photo_url?: string | null
  is_archived: boolean
}

export interface BranchQuery {
  search?: string
  region_id?: number
  branch_type_id?: number
  limit: number // максимум 100
  skip: number
  sort_by?: string // id, index, name, city, address, area, floors, created_at
  sort_order?: 'asc' | 'desc'
}


export type ResourceName = 'electricity' | 'heat' | 'water' | 'gas'

export interface Overview {
  branch_count: number
  cost_rub: string | null // суммы приходят строками
  cost_rows_missing: number // периодов без стоимости
  anomaly_count: number
  overdue_work_count: number
  potential_savings_rub: string | null
  savings_unestimated_count: number // рекомендаций, для которых экономию оценить нельзя
}

// ---- Ресурсы и показания (Арина: /meters, /readings, /consumption). Сверить со Swagger.
/** Ответ сервера на новое показание: расход и стоимость считает backend. */
// ---- Карточка отделения, справочники, пользовательские поля (/dictionaries, /custom-fields)
export interface BranchInput {
  index: string
  name: string
  city: string
  address: string
  region_id: number
  branch_type_id?: number
  area?: number
  floors?: number
  work_hours?: string
  responsible_person?: string
}

export interface BranchPhoto {
  id: number
  url: string // полный адрес, собран из photo_url backend
  uploaded_at?: string | null
}

export type CustomFieldType = 'text' | 'number' | 'date' | 'boolean'

/** Метаданные поля: по ним интерфейс сам рисует поле, без правки кода. */
export interface CustomField {
  id: number
  key: string // латиница, уникальный ключ поля
  label: string
  type: CustomFieldType
  required?: boolean
  branch_type_id?: number | null // null = поле для всех отделений
}

/** Ответ GET /branches/{id}/custom-values: определение поля вместе со значением. */
export interface CustomValue {
  field_id: number
  key: string
  name: string
  field_type: CustomFieldType
  is_required: boolean
  value: string | number | boolean | null
}

export interface DictItem {
  id: number
  name: string
  unit?: string | null
  code?: string | null
  description?: string | null
  is_archived?: boolean
}

// ---- Аналитика: /api/analytics/* (по коду backend). Числа приходят строками, период месячный.
export interface AnalyticsQuery {
  date_from: string // YYYY-MM-DD, обязательный
  date_to: string // YYYY-MM-DD, обязательный
  region_id?: number
  branch_id?: number
  branch_type_id?: number
  resource_type_id?: number
  threshold_pct?: number // порог отклонения, по умолчанию 30
}
export type OverviewQuery = AnalyticsQuery

export interface ResourceType {
  id: number
  name: string
  unit: string
}

export interface ConsumptionRow {
  branch_id: number
  branch_name: string
  region_id: number
  resource_type_id: number
  unit: string
  period_start: string
  period_end: string // начало следующего месяца
  consumption: string | null
  cost_rub: string | null
  per_m2: string | null
  per_visitor: string | null
  attendance: number | null
  quality: 'actual' | 'missing'
  change_previous_pct: string | null
  change_year_pct: string | null
}

export interface CompareRow {
  branch_id: number
  branch_name: string
  resource_type_id: number
  unit: string
  consumption: string | null
  cost_rub: string | null
  per_m2: string | null
  per_visitor: string | null
  periods: number
  complete: boolean
}

export type AnomalyStatus = 'alert' | 'normal' | 'insufficient_data'
export type ComparisonMethod = 'own_seasonal_median' | 'peer_median' | null

export interface AnomalyRow {
  branch_id: number
  branch_name: string
  resource_type_id: number
  unit: string
  period_start: string
  period_end: string
  status: AnomalyStatus
  method: ComparisonMethod
  attention: 'high' | 'none'
  actual: string | null
  baseline: string | null
  difference: string | null
  deviation_pct: string | null
  peer_baseline_per_m2: string | null
  quality: string
}

export interface RecommendationRow {
  branch_id: number
  resource_type_id: number
  period_start: string
  period_end: string
  possible_cause: string
  action: string
  basis: {
    actual: string | null
    target: string | null
    unit: string
    comparison_method: ComparisonMethod
    related_open_work_ids: number[]
  }
  tariff_rub_per_unit: string | null
  potential_savings_rub: string | null
  assumption: string
}

// ---- Ресурсы, тарифы, посещаемость, импорт (контракт Арины: /api/readings, /api/tariffs, /api/attendance, /api/import)
export interface Meter {
  id: number
  branch_id: number
  resource_type_id: number // название и единица в справочнике resource_types
  serial_number: string
  install_date?: string | null
  next_verification_date?: string | null
  initial_reading?: number | null
  last_reading?: { value: number; date: string } | null // собирается из GET /readings
}

export interface NewMeter {
  branch_id: number
  resource_type_id: number
  serial_number: string
  install_date: string // ГГГГ-ММ-ДДTЧЧ:ММ:СС
  next_verification_date?: string
  initial_reading?: number
}

export interface NewReading {
  meter_id: number
  reading_date: string // ГГГГ-ММ-ДДTЧЧ:ММ:СС
  value: number
}

/** Расход и стоимость считает backend. Если тарифа нет, tariff_missing = true, а cost = 0 (это не бесплатно). */
export interface ReadingResult {
  id: number
  meter_id: number
  reading_date: string
  value: number
  consumption: number | string | null
  cost: number | string | null
  tariff_missing: boolean
}

export interface Tariff {
  id: number
  resource_type_id: number
  price: number | string
  valid_from: string
  valid_to: string | null
}

export interface NewTariff {
  resource_type_id: number
  price: number
  valid_from: string
  valid_to?: string
}

export interface AttendanceInput {
  branch_id: number
  year: number
  month: number
  visitors_count: number
}

export interface AttendanceRecord extends AttendanceInput {
  id: number
}

export interface ImportResult {
  total_rows: number
  success_count: number
  error_count: number
  errors: Record<string, unknown>[]
}

// ---- Эксплуатация: GET /api/maintenance (контракт Егора)
export type WorkStatus = 'planned' | 'in_progress' | 'done' | 'cancelled'

export interface Work {
  branch_name?: string
  id: number
  branch_id: number
  kind: string
  work_type_name: string
  equipment_name: string | null
  planned_date: string
  status: WorkStatus
  is_overdue: boolean
}

export interface WorkQuery {
  skip: number
  limit: number // до 200
  branch_id?: number
  status?: WorkStatus
  date_from?: string
  date_to?: string
}

// ---- ИИ-помощник: POST /api/agent/ask
export interface AgentRequest {
  question: string
  date_from: string
  date_to: string
}

export interface AgentResponse {
  answer: string
  model?: string
  source_counts?: Record<string, number>
  truncated?: Record<string, boolean>
}

export interface NewUser {
  email: string
  password: string
  role: Role
  region_id?: number
  branch_id?: number
}
