function validDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith('0000')) return false
  const date = new Date(`${value}T00:00:00Z`)
  return Number.isFinite(date.getTime()) && date.toISOString().startsWith(value)
}

export function isValidListDateRange(from: string, to: string) {
  return (!from || validDate(from)) && (!to || validDate(to)) && (!from || !to || from <= to)
}

export function useListDateRange(list: ReturnType<typeof useListState>) {
  const from = list.field('from_date')
  const to = list.field('to_date')
  const query = computed(() => isValidListDateRange(from.value, to.value)
    ? { from_date: from.value || undefined, to_date: to.value || undefined }
    : {})

  function apply(fromDate: string, toDate: string) {
    if (isValidListDateRange(fromDate, toDate)) {
      void list.update({ from_date: fromDate, to_date: toDate })
    }
  }
  return { from, to, query, apply }
}
