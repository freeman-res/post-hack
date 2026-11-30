import { http } from './client'
import { API_URL, isMock } from '@/config'
import { delay, MOCK_BRANCHES } from './mock'
import { MOCK_CUSTOM_FIELDS, MOCK_DICT, mockAddPhoto, mockGetValues, mockPhotosFor, mockSaveValues } from './mockBranchDetails'
import type { Branch, BranchInput, BranchPhoto, CustomField, CustomValue, DictItem } from './types'

type Raw = Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any
const unwrap = <T,>(d: T[] | { items: T[] }): T[] => (Array.isArray(d) ? d : d.items)

/** Фото backend отдаёт относительным адресом /uploads/photos/...: достраиваем origin, если API на другом хосте. */
function mediaUrl(path: string): string {
  if (/^(https?:|data:|blob:)/.test(path)) return path
  const origin = /^https?:/.test(API_URL) ? new URL(API_URL).origin : ''
  return origin + path
}

function mockFill(b: Branch, input: BranchInput): Branch {
  return { ...b, ...input, area: input.area ?? null, floors: input.floors ?? null }
}

export async function getBranch(id: number): Promise<Branch> {
  if (isMock('branches')) {
    await delay()
    const b = MOCK_BRANCHES.find((x) => x.id === id)
    if (!b) throw new Error('Отделение не найдено')
    return b
  }
  const { data } = await http.get<Branch>(`/branches/${id}`)
  return data
}

export async function createBranch(input: BranchInput): Promise<Branch> {
  if (isMock('branches')) {
    await delay()
    if (MOCK_BRANCHES.some((b) => b.index === input.index)) throw new Error('Отделение с таким индексом уже существует')
    const b = mockFill({ id: Math.max(...MOCK_BRANCHES.map((x) => x.id)) + 1, is_archived: false } as Branch, input)
    MOCK_BRANCHES.push(b)
    return b
  }
  const { data } = await http.post<Branch>('/branches', input)
  return data
}

export async function updateBranch(id: number, input: BranchInput): Promise<Branch> {
  if (isMock('branches')) {
    await delay()
    const i = MOCK_BRANCHES.findIndex((x) => x.id === id)
    if (i < 0) throw new Error('Отделение не найдено')
    MOCK_BRANCHES[i] = mockFill(MOCK_BRANCHES[i], input)
    return MOCK_BRANCHES[i]
  }
  const { data } = await http.patch<Branch>(`/branches/${id}`, input)
  return data
}

/** Архивирование: DELETE /branches/{id} (история сохраняется, отделение уходит из списка). */
export async function archiveBranch(id: number): Promise<void> {
  if (isMock('branches')) {
    await delay()
    const b = MOCK_BRANCHES.find((x) => x.id === id)
    if (!b) throw new Error('Отделение не найдено')
    b.is_archived = true
    return
  }
  await http.delete(`/branches/${id}`)
}

export async function listPhotos(branchId: number): Promise<BranchPhoto[]> {
  if (isMock('branches')) {
    await delay(150)
    return [...mockPhotosFor(branchId)]
  }
  const { data } = await http.get<{ items: Raw[] }>(`/branches/${branchId}/photos`)
  return data.items.map((p) => ({ id: p.id, url: mediaUrl(p.photo_url), uploaded_at: p.uploaded_at ?? null }))
}

export async function uploadPhoto(branchId: number, file: File): Promise<BranchPhoto> {
  if (isMock('branches')) {
    await delay(200)
    return mockAddPhoto(branchId, file)
  }
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post<{ photo_url: string; photo_id: number }>(`/branches/${branchId}/photos`, form)
  return { id: data.photo_id, url: mediaUrl(data.photo_url) }
}

// ---- Справочники и пользовательские поля (модуль эксплуатации; флаг VITE_MOCK_MAINTENANCE)
export async function listDictionary(kind: string): Promise<DictItem[]> {
  if (isMock('maintenance')) {
    await delay(100)
    return MOCK_DICT[kind] ?? []
  }
  const { data } = await http.get<DictItem[] | { items: DictItem[] }>(`/dictionaries/${kind}`)
  return unwrap(data)
}

/** Определения полей (для формы создания). Активные и не архивные. */
export async function listCustomFields(): Promise<CustomField[]> {
  if (isMock('maintenance')) {
    await delay(100)
    return MOCK_CUSTOM_FIELDS
  }
  const { data } = await http.get<Raw[]>('/custom-fields')
  return data
    .filter((f) => f.is_active && !f.is_archived)
    .map((f) => ({ id: f.id, key: f.key, label: f.name, type: f.field_type, required: f.is_required, branch_type_id: f.branch_type_id ?? null }))
}

/** Поля, применимые к отделению, вместе со значениями. */
export async function getCustomValues(branchId: number): Promise<CustomValue[]> {
  if (isMock('maintenance')) {
    await delay(100)
    return mockGetValues(branchId)
  }
  const { data } = await http.get<CustomValue[]>(`/branches/${branchId}/custom-values`)
  return data
}

/** PUT /branches/{id}/custom-values, тело {values: {ключ: значение}}; null очищает значение. */
export async function saveCustomValues(branchId: number, values: Record<string, unknown>): Promise<CustomValue[]> {
  if (isMock('maintenance')) {
    await delay(100)
    return mockSaveValues(branchId, values)
  }
  const { data } = await http.put<CustomValue[]>(`/branches/${branchId}/custom-values`, { values })
  return data
}
