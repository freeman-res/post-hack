import { http } from './client'
import { isMock } from '@/config'
import { delay } from './mock'
import {
  mockAddAttendance, mockAddTariff, mockCreateMeter, mockCreateReading, mockImport, mockListAttendance, mockListMeters, mockTariffs,
} from './mockResources'
import type {
  AttendanceInput, AttendanceRecord, ImportResult, Meter, NewMeter, NewReading, NewTariff, Paginated, ReadingResult, Tariff,
} from './types'

type Raw = Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any
const unwrap = <T,>(d: T[] | { items: T[] }): T[] => (Array.isArray(d) ? d : d.items)

function normalizeMeter(r: Raw): Meter {
  return {
    id: r.id,
    branch_id: r.branch_id,
    resource_type_id: r.resource_type_id,
    serial_number: r.serial_number ?? '',
    install_date: r.install_date ?? null,
    next_verification_date: r.next_verification_date ?? null,
    initial_reading: r.initial_reading ?? null,
    last_reading: null,
  }
}

/** GET /meters отдаёт список без последнего показания: берём его из GET /readings (самое свежее). */
export async function listMeters(branchId: number): Promise<Paginated<Meter>> {
  if (isMock('resources')) {
    await delay()
    return mockListMeters(branchId)
  }
  const { data } = await http.get<Raw[] | { items: Raw[] }>('/meters', { params: { branch_id: branchId, limit: 100, skip: 0 } })
  const items = await Promise.all(
    unwrap(data).map(async (raw) => {
      const meter = normalizeMeter(raw)
      try {
        const res = await http.get<{ items: Raw[] }>('/readings', { params: { meter_id: meter.id, limit: 1 } })
        const last = res.data.items?.[0]
        if (last) meter.last_reading = { value: Number(last.value), date: String(last.reading_date) }
      } catch {
        // последнее показание необязательно: без него карточка счётчика всё равно показывается
      }
      return meter
    }),
  )
  return { items, total: items.length }
}

export async function createMeter(body: NewMeter): Promise<Meter> {
  if (isMock('resources')) {
    await delay()
    return mockCreateMeter(body)
  }
  const { data } = await http.post<Raw>('/meters', body)
  return normalizeMeter(data)
}

export async function createReading(body: NewReading): Promise<ReadingResult> {
  if (isMock('resources')) {
    await delay()
    return mockCreateReading(body)
  }
  const { data } = await http.post<ReadingResult>('/readings', body)
  return data
}

// ---- тарифы: GET /tariffs в контракте есть, создание (POST) предполагаем по аналогии
export async function listTariffs(): Promise<Tariff[]> {
  if (isMock('resources')) {
    await delay(150)
    return [...mockTariffs]
  }
  const { data } = await http.get<Tariff[] | { items: Tariff[] }>('/tariffs')
  return unwrap(data)
}

export async function createTariff(body: NewTariff): Promise<Tariff> {
  if (isMock('resources')) {
    await delay()
    return mockAddTariff(body)
  }
  const { data } = await http.post<Tariff>('/tariffs', body)
  return data
}

// ---- посещаемость: POST в контракте есть, список (GET ?branch_id=) предполагаем
export async function listAttendance(branchId: number): Promise<AttendanceRecord[]> {
  if (isMock('resources')) {
    await delay(150)
    return mockListAttendance(branchId)
  }
  const { data } = await http.get<AttendanceRecord[] | { items: AttendanceRecord[] }>('/attendance', { params: { branch_id: branchId } })
  return unwrap(data)
}

export async function saveAttendance(body: AttendanceInput): Promise<AttendanceRecord> {
  if (isMock('resources')) {
    await delay()
    return mockAddAttendance(body)
  }
  const { data } = await http.post<AttendanceRecord>('/attendance', body)
  return data
}

// ---- импорт показаний: POST /import/readings (multipart, поле file; колонки serial_number, reading_date, value)
export async function importReadings(file: File): Promise<ImportResult> {
  if (isMock('resources')) {
    await delay(600)
    return mockImport(file)
  }
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post<ImportResult>('/import/readings', form, { timeout: 120000 })
  return data
}
