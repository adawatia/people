import { monthBounds, parseDateEntry } from '~/utils/dateEntry'

export function useRecordPeriod(list: ReturnType<typeof useListState>, defaultMonth: string) {
  const monthField = list.field('month', defaultMonth)
  const dates = useListDateRange(list)
  const month = computed(() => {
    const value = parseDateEntry(monthField.value, 'month')
    return value && value >= '2000-01' && value <= '2100-12' ? value : defaultMonth
  })
  const hasRange = computed(() => Boolean(dates.query.value.from_date && dates.query.value.to_date))
  const bounds = computed(() => {
    if (hasRange.value) return dates.query.value
    const { from, to } = monthBounds(month.value)
    return { from_date: from, to_date: to }
  })

  function setMonth(value: string) {
    void list.update({ month: value, from_date: '', to_date: '' })
  }

  return { month, dates, hasRange, bounds, setMonth }
}
