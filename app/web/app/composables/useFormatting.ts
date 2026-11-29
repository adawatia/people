export function localDateKey(date: Date = new Date()): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function extractApiError(err: unknown, fallback: string): string {
  const e = err as { data?: { detail?: unknown, statusMessage?: unknown }, statusMessage?: unknown, message?: unknown } | null
  if (typeof e?.data?.detail === 'string' && e.data.detail) return e.data.detail
  if (typeof e?.data?.statusMessage === 'string' && e.data.statusMessage) return e.data.statusMessage
  if (typeof e?.statusMessage === 'string' && e.statusMessage) return e.statusMessage
  if (typeof e?.message === 'string' && e.message) return e.message
  return fallback
}

export function useFormatting() {
  const { locale } = useI18n()
  const intlLocale = computed(() => (locale.value === 'hi' ? 'hi-IN' : 'en-IN'))

  function formatDate(val: string | Date | null | undefined, options: Intl.DateTimeFormatOptions = { day: '2-digit', month: 'short', year: 'numeric' }): string {
    if (!val) return '—'
    const parsed = val instanceof Date ? val : new Date(val.includes('T') ? val : `${val}T00:00:00`)
    if (Number.isNaN(parsed.getTime())) return '—'
    return parsed.toLocaleDateString(intlLocale.value, options)
  }

  function formatDateTime(val: string | Date | null | undefined): string {
    if (!val) return '—'
    const parsed = val instanceof Date ? val : new Date(val)
    if (Number.isNaN(parsed.getTime())) return '—'
    return parsed.toLocaleString(intlLocale.value, {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  function formatTime(val: string | null | undefined): string {
    if (!val) return '—'
    const normalized = val.includes('T') ? val : `1970-01-01T${val}`
    const parsed = new Date(normalized)
    if (Number.isNaN(parsed.getTime())) return val.slice(0, 5)
    return parsed.toLocaleTimeString(intlLocale.value, { hour: '2-digit', minute: '2-digit', hour12: false })
  }

  function formatDuration(minutes: number | null | undefined): string {
    if (!minutes || minutes <= 0) return '0m'
    const hrs = Math.floor(minutes / 60)
    const mins = minutes % 60
    if (hrs && mins) return `${hrs}h ${mins}m`
    if (hrs) return `${hrs}h`
    return `${mins}m`
  }

  return {
    intlLocale,
    localDateKey,
    extractApiError,
    formatDate,
    formatDateTime,
    formatTime,
    formatDuration
  }
}
