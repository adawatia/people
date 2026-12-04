import type { LocationQueryRaw } from 'vue-router'

export type ListSort = { column: string, order: 'asc' | 'desc' }

interface ListQuery {
  page: number
  page_size: number
  search: string | undefined
  sort_by: string | undefined
  sort_order: ListSort['order']
}

interface ListOptions {
  sortable?: string[]
  preserve?: string[]
}

/** Route state is the source of truth, so refresh and browser history restore a list. */
export function useListState(defaults: Record<string, string> = {}, prefix = '', options: ListOptions = {}) {
  const route = useRoute()
  const router = useRouter()
  const key = (name: string) => `${prefix}${name}`
  const value = (name: string, fallback = '') => typeof route.query[key(name)] === 'string' ? String(route.query[key(name)]) : fallback
  const defaultOrder = defaults.sort_order === 'asc' ? 'asc' : 'desc'
  const fields = { ...defaults }
  delete fields.sort_order
  const sort = computed<ListSort>(() => {
    const column = value('sort_by')
    if (!options.sortable?.includes(column)) return { column: '', order: defaultOrder }
    const order = value('sort_order', defaultOrder)
    return { column, order: order === 'asc' || order === 'desc' ? order : defaultOrder }
  })

  function update(values: Record<string, string | number>, reset = true) {
    const query: LocationQueryRaw = { ...route.query, [key('page_size')]: undefined }
    if (!sort.value.column) {
      query[key('sort_by')] = undefined
      query[key('sort_order')] = undefined
    }
    for (const [name, entry] of Object.entries(values)) {
      if (String(entry) === (defaults[name] ?? fields[name] ?? '') || entry === '') query[key(name)] = undefined
      else query[key(name)] = String(entry)
    }
    if (reset) query[key('page')] = undefined
    return router.push({ query })
  }
  function field(name: string, fallback = fields[name] ?? '') {
    fields[name] = fallback
    return computed({ get: () => value(name, fallback), set: (next) => {
      void update({ [name]: next })
    } })
  }
  function setSort(next: ListSort) {
    if (options.sortable?.includes(next.column)) {
      void update({ sort_by: next.column, sort_order: next.order === defaultOrder ? '' : next.order })
    }
  }
  const page = computed({
    get: () => {
      const requested = Number(value('page', '1'))
      return Number.isSafeInteger(requested) ? Math.max(1, requested) : 1
    },
    set: (next) => { void update({ page: next === 1 ? '' : next }, false) }
  })
  const pageSize = computed({ get: () => 25, set: () => undefined })
  onMounted(() => {
    if (key('page_size') in route.query) {
      void router.replace({ query: { ...route.query, [key('page_size')]: undefined } })
    }
  })

  const search = ref(value('search'))
  let timer: ReturnType<typeof setTimeout> | undefined
  watch(search, (next) => {
    clearTimeout(timer)
    timer = setTimeout(() => {
      if (next.trim() !== value('search')) void update({ search: next.trim() })
    }, 300)
  })
  watch(() => route.query[key('search')], () => {
    clearTimeout(timer)
    search.value = value('search')
  })
  onBeforeUnmount(() => clearTimeout(timer))

  const query = computed<ListQuery>((previous) => {
    const next = {
      page: page.value,
      page_size: 25,
      search: value('search') || undefined,
      sort_by: sort.value.column || undefined,
      sort_order: sort.value.order
    }
    return previous && (Object.keys(next) as (keyof typeof next)[]).every(key => next[key] === previous[key])
      ? previous
      : next
  })
  const filterFields = () => Object.entries(fields).filter(([name]) => name !== 'search' && !options.preserve?.includes(name))
  const activeCount = computed(() => Number(Boolean(search.value.trim() || value('search')))
    + filterFields().filter(([name, fallback]) => value(name, fallback) !== fallback).length)
  const active = computed(() => activeCount.value > 0)
  function clear() {
    clearTimeout(timer)
    search.value = ''
    void update({ ...Object.fromEntries(filterFields()), search: '' })
  }
  return { page, pageSize, search, sort, setSort, query, field, active, activeCount, clear, update }
}
