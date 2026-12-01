import type { BranchPhoto, CustomField, CustomValue, DictItem } from './types'

export const MOCK_DICT: Record<string, DictItem[]> = {
  branch_types: [
    { id: 1, name: 'Городское ОПС' },
    { id: 2, name: 'Сельское ОПС' },
    { id: 3, name: 'Почтамт' },
    { id: 4, name: 'Сортировочный центр' },
  ],
}

// Пользовательские поля четырёх типов: текст, число, дата, да/нет (формат как у backend)
export const MOCK_CUSTOM_FIELDS: CustomField[] = [
  { id: 1, key: 'energy_class', label: 'Класс энергоэффективности', type: 'text', branch_type_id: null },
  { id: 2, key: 'input_power_kw', label: 'Мощность вводного автомата, кВт', type: 'number', branch_type_id: null },
  { id: 3, key: 'last_audit_date', label: 'Дата последнего энергоаудита', type: 'date', branch_type_id: null },
  { id: 4, key: 'has_solar', label: 'Есть солнечные панели', type: 'boolean', branch_type_id: null },
]

const stored = new Map<number, Record<string, unknown>>()

export function mockGetValues(branchId: number): CustomValue[] {
  const v = stored.get(branchId) ?? {}
  return MOCK_CUSTOM_FIELDS.map((f) => ({
    field_id: f.id, key: f.key, name: f.label, field_type: f.type, is_required: !!f.required,
    value: (v[f.key] as CustomValue['value']) ?? null,
  }))
}

export function mockSaveValues(branchId: number, values: Record<string, unknown>): CustomValue[] {
  stored.set(branchId, { ...(stored.get(branchId) ?? {}), ...values })
  return mockGetValues(branchId)
}

const photos = new Map<number, BranchPhoto[]>()
let photoId = 1

function placeholder(n: number): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="220"><rect width="100%" height="100%" fill="#dbe7fa"/><text x="50%" y="50%" text-anchor="middle" fill="#0b5cc7" font-family="sans-serif" font-size="18">Фото ${n}</text></svg>`
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`
}

export function mockPhotosFor(branchId: number): BranchPhoto[] {
  if (!photos.has(branchId)) {
    photos.set(branchId, [1, 2].map((n) => ({ id: photoId++, url: placeholder(n) })))
  }
  return photos.get(branchId)!
}

export function mockAddPhoto(branchId: number, file: File): BranchPhoto {
  const p: BranchPhoto = { id: photoId++, url: URL.createObjectURL(file) }
  mockPhotosFor(branchId).push(p)
  return p
}
