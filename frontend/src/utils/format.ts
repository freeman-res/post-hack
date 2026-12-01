export const NO_DATA = 'нет данных'

const rub = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 })
const num = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 })
const dateFmt = new Intl.DateTimeFormat('ru-RU')

type Numeric = number | string | null | undefined

/** Backend отдаёт суммы строками: приводим к числу. Пустое и нечисловое значение это null. */
export function toNumber(v: Numeric): number | null {
  if (v == null || v === '') return null
  const n = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(n) ? n : null
}

/** null/undefined показываем явно как «нет данных», а не как 0. */
export const formatRub = (v?: Numeric): string => {
  const n = toNumber(v)
  return n == null ? NO_DATA : rub.format(n)
}
export const formatNumber = (v?: Numeric, unit?: string): string => {
  const n = toNumber(v)
  return n == null ? NO_DATA : `${num.format(n)}${unit ? ` ${unit}` : ''}`
}
export const formatPercent = (v?: Numeric): string => {
  const n = toNumber(v)
  return n == null ? NO_DATA : `${num.format(n)} %`
}
export const formatDate = (v?: string | null): string => {
  if (!v) return NO_DATA
  const d = new Date(v)
  return Number.isNaN(d.getTime()) ? NO_DATA : dateFmt.format(d)
}

/** Процент со знаком: +12,5 % / −3 %. */
export const formatSignedPercent = (v?: Numeric): string => {
  const n = toNumber(v)
  if (n == null) return NO_DATA
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${num.format(Math.abs(n))} %`
}
