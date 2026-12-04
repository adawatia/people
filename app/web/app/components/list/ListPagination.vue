<script setup lang="ts">
const props = defineProps<{ total: number, totalPages?: number, loading?: boolean, label?: string }>()
const { t } = useI18n()
const page = defineModel<number>('page', { required: true })
const pageSize = defineModel<number>('pageSize', { required: true })
const pages = computed(() => Math.max(1, props.totalPages ?? Math.ceil(props.total / pageSize.value)))
const start = computed(() => props.total ? (page.value - 1) * pageSize.value + 1 : 0)
const end = computed(() => Math.min(page.value * pageSize.value, props.total))
const desktopItems = computed(() => {
  if (pages.value <= 7) return Array.from({ length: pages.value }, (_, index) => index + 1)
  const current = Math.min(page.value, pages.value)
  const first = Math.max(2, current - 1)
  const last = Math.min(pages.value - 1, current + 1)
  const items: (number | 'ellipsis')[] = [1]
  if (first > 2) items.push('ellipsis')
  for (let item = first; item <= last; item++) items.push(item)
  if (last < pages.value - 1) items.push('ellipsis')
  items.push(pages.value)
  return items
})
const mobileItems = computed(() => {
  const current = Math.min(page.value, pages.value)
  return [Math.max(1, current - 1), current, Math.min(pages.value, current + 1)]
    .filter((item, index, values) => values.indexOf(item) === index)
})
watch([() => props.total, () => props.loading], () => {
  if (!props.loading && page.value > pages.value) page.value = pages.value
})
function pageLabel(target: number) {
  return t('common.pageOf', { page: target, pages: pages.value })
}
</script>

<template>
  <nav
    v-if="total > 0 || loading"
    :aria-label="t('common.resultsPagination')"
    class="my-4 flex flex-col gap-3 border-t border-[var(--people-border)] pt-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-4"
  >
    <p
      class="text-sm text-muted tabular-nums"
      aria-live="polite"
    >
      {{ t('common.showingRange', { start, end, total, label: label || t('common.results') }) }}
    </p>

    <div
      v-if="pages > 1"
      class="hidden items-center gap-1 sm:flex"
    >
      <UButton
        :aria-label="t('common.previous')"
        icon="i-lucide-chevron-left"
        color="neutral"
        variant="outline"
        class="min-h-10"
        :disabled="loading || page <= 1"
        @click="page--"
      />
      <template
        v-for="(item, index) in desktopItems"
        :key="`${item}-${index}`"
      >
        <span
          v-if="item === 'ellipsis'"
          class="px-2 text-sm text-muted"
          aria-hidden="true"
        >
          …
        </span>
        <UButton
          v-else
          :aria-label="pageLabel(item)"
          :aria-current="page === item ? 'page' : undefined"
          color="neutral"
          :variant="page === item ? 'soft' : 'ghost'"
          class="min-h-10 min-w-10 justify-center tabular-nums"
          :disabled="loading"
          @click="page = item"
        >
          {{ item }}
        </UButton>
      </template>
      <UButton
        :aria-label="t('common.next')"
        trailing-icon="i-lucide-chevron-right"
        color="neutral"
        variant="outline"
        class="min-h-10"
        :disabled="loading || page >= pages"
        @click="page++"
      />
    </div>

    <div
      v-if="pages > 1"
      class="flex items-center justify-between gap-2 sm:hidden"
    >
      <UButton
        variant="outline"
        color="neutral"
        icon="i-lucide-chevron-left"
        class="min-h-12"
        :disabled="loading || page <= 1"
        @click="page--"
      >
        {{ t('common.previous') }}
      </UButton>
      <UButton
        v-for="item in mobileItems"
        :key="item"
        :aria-label="pageLabel(item)"
        :aria-current="page === item ? 'page' : undefined"
        color="neutral"
        :variant="page === item ? 'soft' : 'ghost'"
        class="min-h-12 min-w-10 justify-center tabular-nums"
        :disabled="loading"
        @click="page = item"
      >
        {{ item }}
      </UButton>
      <UButton
        variant="outline"
        color="neutral"
        trailing-icon="i-lucide-chevron-right"
        class="min-h-12"
        :disabled="loading || page >= pages"
        @click="page++"
      >
        {{ t('common.next') }}
      </UButton>
    </div>
  </nav>
</template>
