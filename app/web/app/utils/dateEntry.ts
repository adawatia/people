import { parseDate } from '@internationalized/date'

export type DatePrecision = 'date' | 'month' | 'year'

export function parseDateEntry(text: string, precision: DatePrecision = 'date'): string | undefined {
  const value = text.trim()
  if (!value) return ''
  const localDate = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(value)
  const localMonth = /^(\d{1,2})\/(\d{4})$/.exec(value)
  const pad = (part?: string) => (part || '').padStart(2, '0')
  const iso = precision === 'date' && localDate
    ? `${localDate[3]}-${pad(localDate[2])}-${pad(localDate[1])}`
    : precision === 'month' && localMonth ? `${localMonth[2]}-${pad(localMonth[1])}` : value
  const pattern = precision === 'date' ? /^\d{4}-\d{2}-\d{2}$/ : precision === 'month' ? /^\d{4}-\d{2}$/ : /^\d{4}$/
  if (!pattern.test(iso) || iso.startsWith('0000')) return
  try {
    parseDate(iso + (precision === 'year' ? '-01-01' : precision === 'month' ? '-01' : ''))
    return iso
  } catch {
    return undefined
  }
}

export function formatDateEntry(value: string, precision: DatePrecision = 'date') {
  const iso = parseDateEntry(value, precision)
  if (!iso || precision === 'year') return value
  return iso.split('-').reverse().join('/')
}

export function monthBounds(value: string) {
  const first = parseDate(`${value}-01`)
  return { from: first.toString(), to: first.add({ months: 1 }).subtract({ days: 1 }).toString() }
}

export function datePresets() {
  const today = parseDate(localDateKey())
  const current = monthBounds(today.toString().slice(0, 7))
  const previous = monthBounds(parseDate(current.from).subtract({ months: 1 }).toString().slice(0, 7))
  return [
    { key: 'thisMonth', ...current },
    { key: 'lastMonth', ...previous },
    { key: 'lastSevenDays', from: today.subtract({ days: 6 }).toString(), to: today.toString() },
    { key: 'lastThirtyDays', from: today.subtract({ days: 29 }).toString(), to: today.toString() }
  ]
}
