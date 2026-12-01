// Мок серверной логики ресурсов: на настоящем backend расход и стоимость считает сервер.
import { MOCK_RESOURCE_TYPES } from './mockAnalytics'
import type {
  AttendanceInput, AttendanceRecord, ImportResult, Meter, NewMeter, NewReading, NewTariff, Paginated, ReadingResult, Tariff,
} from './types'

const PRICE: Record<number, number> = { 1: 8, 2: 2400, 3: 45, 4: 7 }
const START: Record<number, { value: number; verification: string }> = {
  1: { value: 12400, verification: '2027-03-15' },
  2: { value: 310.5, verification: '2026-09-01' }, // просрочена: для проверки отображения
  3: { value: 842, verification: '2027-06-30' },
  4: { value: 2150, verification: '2028-01-20' },
}

const meters = new Map<number, Meter[]>()
let nextId = 1000

function metersFor(branchId: number): Meter[] {
  if (!meters.has(branchId)) {
    meters.set(
      branchId,
      MOCK_RESOURCE_TYPES.map((r, i) => {
        // У отделения №1 показания как в контрольном примере (12400), у остальных отличаются
        const off = ((branchId - 1) * 137) % 900
        const value = r.id === 2 ? Math.round((START[r.id].value + off / 10) * 10) / 10 : START[r.id].value + off
        const verification = r.id === 2 && branchId % 3 === 0 ? '2027-02-01' : START[r.id].verification
        return {
          id: branchId * 10 + i,
          branch_id: branchId,
          resource_type_id: r.id,
          serial_number: `${['ЭЛ', 'ТП', 'ВД', 'ГЗ'][i]}-${branchId}${i}`,
          last_reading: { value, date: '2026-10-31' },
          next_verification_date: verification,
        }
      }),
    )
  }
  return meters.get(branchId)!
}

export const mockListMeters = (branchId: number): Paginated<Meter> => {
  const items = metersFor(branchId)
  return { items, total: items.length }
}

export function mockCreateMeter(b: NewMeter): Meter {
  if ([...meters.values()].flat().some((m) => m.serial_number === b.serial_number)) {
    throw new Error('Счётчик с таким серийным номером уже существует')
  }
  const m: Meter = {
    id: nextId++,
    branch_id: b.branch_id,
    resource_type_id: b.resource_type_id,
    serial_number: b.serial_number,
    install_date: b.install_date,
    initial_reading: b.initial_reading ?? 0,
    last_reading: null,
    next_verification_date: b.next_verification_date ?? null,
  }
  metersFor(b.branch_id).push(m)
  return m
}

export function mockCreateReading(b: NewReading): ReadingResult {
  const meter = [...meters.values()].flat().find((m) => m.id === b.meter_id)
  if (!meter) throw new Error('Счётчик не найден')
  const prev = meter.last_reading?.value
  if (prev != null && b.value < prev) {
    throw new Error('Показание меньше предыдущего. Замена или сброс счётчика оформляется отдельно.')
  }
  const consumption = prev == null ? 0 : Math.round((b.value - prev) * 100) / 100
  const price = PRICE[meter.resource_type_id]
  meter.last_reading = { value: b.value, date: b.reading_date.slice(0, 10) }
  return {
    id: nextId++, meter_id: b.meter_id, reading_date: b.reading_date, value: b.value,
    consumption, cost: price == null ? 0 : Math.round(consumption * price * 100) / 100, tariff_missing: price == null,
  }
}

// ---- тарифы
export const mockTariffs: Tariff[] = MOCK_RESOURCE_TYPES.map((r) => ({
  id: r.id, resource_type_id: r.id, price: PRICE[r.id], valid_from: '2026-01-01T00:00:00', valid_to: null,
}))

export function mockAddTariff(t: NewTariff): Tariff {
  const created: Tariff = { id: nextId++, resource_type_id: t.resource_type_id, price: t.price, valid_from: t.valid_from, valid_to: t.valid_to ?? null }
  mockTariffs.push(created)
  return created
}

// ---- посещаемость
const attendance: AttendanceRecord[] = []

export const mockListAttendance = (branchId: number): AttendanceRecord[] =>
  attendance.filter((a) => a.branch_id === branchId).sort((a, b) => b.year * 12 + b.month - (a.year * 12 + a.month))

export function mockAddAttendance(a: AttendanceInput): AttendanceRecord {
  const rec = { ...a, id: nextId++ }
  attendance.push(rec)
  return rec
}

// ---- импорт показаний
export async function mockImport(file: File): Promise<ImportResult> {
  if (file.name.toLowerCase().endsWith('.csv')) {
    const lines = (await file.text()).split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
    const rows = lines.slice(1)
    const errors: Record<string, unknown>[] = []
    rows.forEach((line, i) => {
      const [serial, date, value] = line.split(/[,;]/)
      if (!serial || !date || value === undefined || Number.isNaN(Number(value))) {
        errors.push({ row: i + 2, error: 'Не заполнено обязательное поле или значение не число' })
      }
    })
    return { total_rows: rows.length, success_count: rows.length - errors.length, error_count: errors.length, errors }
  }
  return {
    total_rows: 10, success_count: 8, error_count: 2,
    errors: [
      { row: 4, error: 'Счётчик с таким серийным номером не найден' },
      { row: 9, error: 'Показание меньше предыдущего' },
    ],
  }
}
