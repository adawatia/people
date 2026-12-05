<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

const { t } = useI18n()

defineOptions({ inheritAttrs: false })
const props = defineProps<{ endpoint: string, label: string, filters?: Record<string, unknown>, clearable?: boolean }>()
const model = defineModel<number>({ default: 0 })
const api = useHrmsApi()
const trigger = useTemplateRef('trigger')
const selectionId = useId()
async function clearSelection() {
  model.value = 0
  await nextTick()
  trigger.value?.triggerRef?.focus()
}
const search = ref('')
const debounced = ref('')
const page = ref(1)
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    page.value = 1
    debounced.value = value.trim()
  }, 300)
})
onBeforeUnmount(() => clearTimeout(timer))
watch(() => props.filters, () => {
  page.value = 1
}, { deep: true })
const instanceId = useId()
const lookupKey = computed(() => {
  if (!debounced.value && page.value === 1) {
    return `lookup:${props.endpoint}:${JSON.stringify(props.filters || {})}`
  }
  return `lookup:${instanceId}`
})
const { data, pending, error, refresh } = useLazyAsyncData(lookupKey, (_app, { signal }) => api.request<PaginatedResponse<{ id: number, name: string }>>(props.endpoint, { signal, query: { ...props.filters, page: page.value, page_size: 25, search: debounced.value || undefined } }), { watch: [page, debounced, () => props.filters] })
type Option = { id: number, name: string }

const selected = shallowRef<Option>()
const resolving = ref(false)
const itemEndpoints = new Set(['org/units', 'org/departments', 'designations'])
let cachedEndpoint = ''
watch([model, () => props.endpoint, data], async ([value, endpoint, response], _old, onCleanup) => {
  const item = response?.items.find(option => option.id === value)
  if (item) {
    cachedEndpoint = endpoint
    selected.value = item
  } else if (!value || cachedEndpoint !== endpoint || selected.value?.id !== value) {
    selected.value = undefined
  }
  resolving.value = false
  const path = endpoint.replace(/\/$/, '')
  if (!value || selected.value || !response || !itemEndpoints.has(path)) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  resolving.value = true
  try {
    const option = await api.request<Option>(`${path}/${value}`, { signal: controller.signal })
    if (!controller.signal.aborted) {
      cachedEndpoint = endpoint
      selected.value = option
    }
  } catch {
    // Keep the saved ID and let the user choose or clear the unavailable option.
  } finally {
    if (!controller.signal.aborted) resolving.value = false
  }
}, { immediate: true })
const items = computed(() => [
  { id: 0, name: props.label },
  ...(selected.value && !data.value?.items.some(item => item.id === selected.value?.id) ? [selected.value] : []),
  ...(data.value?.items || [])
])
const selectedName = computed(() => model.value
  ? selected.value?.name || (resolving.value || pending.value ? '…' : t('common.lookupSelectedUnavailable'))
  : props.label)
const lookupSearchInput = computed(() => ({
  'placeholder': t('common.lookupSearch'),
  'aria-label': t('common.lookupSearch')
}))
const showPagination = computed(() => page.value > 1 || Boolean(data.value?.has_next))
</script>

<template>
  <div
    class="people-remote-select"
    :class="$attrs.class"
  >
    <USelectMenu
      ref="trigger"
      v-bind="$attrs"
      v-model="model"
      v-model:search-term="search"
      :items="items"
      value-key="id"
      label-key="name"
      :ignore-filter="true"
      :loading="pending || resolving"
      :search-input="lookupSearchInput"
      :content="{ align: 'start', collisionPadding: 8 }"
      :ui="{ content: 'remote-options', itemLabel: 'whitespace-normal break-words leading-normal' }"
      :aria-describedby="model ? selectionId : undefined"
      :aria-label="label"
      class="min-w-0 flex-1"
    >
      <span
        :id="selectionId"
        class="min-w-0 whitespace-normal break-words text-left leading-normal"
      >
        {{ selectedName }}
      </span>
      <template #content-bottom>
        <UAlert
          v-if="error"
          :title="t('common.optionsLoadError')"
          color="error"
          :actions="[{ label: t('common.retry'), onClick: () => refresh() }]"
        />
        <div
          v-if="showPagination"
          class="flex shrink-0 items-center justify-between gap-2 border-t border-default p-2"
        >
          <UButton
            :aria-label="t('common.previousOptions')"
            icon="i-lucide-chevron-left"
            variant="ghost"
            :disabled="pending || page <= 1"
            @click.stop="page--"
          />
          <span class="text-xs">{{ t('common.lookupPageSummary', { page, pages: data?.total_pages || 1, total: data?.total || 0 }) }}</span>
          <UButton
            :aria-label="t('common.nextOptions')"
            icon="i-lucide-chevron-right"
            variant="ghost"
            :disabled="pending || !data?.has_next"
            @click.stop="page++"
          />
        </div>
      </template>
    </USelectMenu>
    <UTooltip
      v-if="clearable && model !== 0"
      :text="t('common.clearSelection', { label })"
    >
      <UButton
        type="button"
        icon="i-lucide-x"
        color="neutral"
        variant="ghost"
        :aria-label="t('common.clearSelection', { label })"
        class="min-h-11 min-w-11 justify-center"
        @click="clearSelection"
      />
    </UTooltip>
  </div>
</template>
