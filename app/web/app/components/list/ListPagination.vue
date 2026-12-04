<script setup lang="ts">
const props = defineProps<{ total: number, totalPages?: number, loading?: boolean, label?: string }>()
const { t } = useI18n()
const page = defineModel<number>('page', { required: true })
const pageSize = defineModel<number>('pageSize', { required: true })
const pages = computed(() => Math.max(1, props.totalPages ?? Math.ceil(props.total / pageSize.value)))
const start = computed(() => props.total ? (page.value - 1) * pageSize.value + 1 : 0)
const end = computed(() => Math.min(page.value * pageSize.value, props.total))
watch(pageSize, () => {
  if (page.value !== 1) page.value = 1
})
watch([() => props.total, () => props.loading], () => {
  if (!props.loading && page.value > pages.value) page.value = pages.value
})
</script>

<template>
  <nav
    v-if="total > 0 || loading"
    :aria-label="t('common.resultsPagination')"
    class="my-4 flex flex-col gap-3 border-t border-[var(--people-border)] pt-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-4"
  >
    <div class="list-pagination-summary flex items-center justify-between gap-3 sm:contents">
      <p
        class="text-sm text-muted tabular-nums"
        aria-live="polite"
      >
        {{ t('common.showingRange', { start, end, total, label: label || t('common.results') }) }}
      </p>
      <UFormField
        :label="t('common.rowsPerPage')"
        orientation="horizontal"
        class="shrink-0 sm:order-3 max-sm:hidden"
      >
        <USelect
          v-model="pageSize"
          :items="[10, 25, 50, 100]"
          :disabled="loading"
          :aria-label="t('common.rowsPerPage')"
          class="w-20 max-sm:min-h-11"
        />
      </UFormField>
      <details class="list-pagination-options sm:hidden">
        <summary>{{ t('common.rowsPerPage') }}: {{ pageSize }}</summary>
        <select
          v-model.number="pageSize"
          :disabled="loading"
          :aria-label="t('common.rowsPerPage')"
        >
          <option
            v-for="size in [10, 25, 50, 100]"
            :key="size"
            :value="size"
          >
            {{ size }}
          </option>
        </select>
      </details>
    </div>

    <div
      v-if="pages > 1"
      class="hidden items-center justify-center sm:order-2 sm:flex"
    >
      <UPagination
        v-model:page="page"
        :total="total"
        :items-per-page="pageSize"
        :disabled="loading"
        :sibling-count="1"
      />
    </div>

    <div
      v-if="pages > 1"
      class="flex w-full items-center justify-between gap-2 sm:hidden"
    >
      <UButton
        variant="outline"
        color="neutral"
        icon="i-lucide-chevron-left"
        class="min-h-11"
        :disabled="loading || page <= 1"
        @click="page--"
      >
        {{ t('common.previous') }}
      </UButton>
      <span class="text-sm font-medium text-muted tabular-nums">
        {{ t('common.pageOf', { page, pages }) }}
      </span>
      <UButton
        variant="outline"
        color="neutral"
        trailing-icon="i-lucide-chevron-right"
        class="min-h-11"
        :disabled="loading || page >= pages"
        @click="page++"
      >
        {{ t('common.next') }}
      </UButton>
    </div>
  </nav>
</template>
