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
    :aria-label="t('common.resultsPagination')"
    class="my-4 flex flex-wrap items-center justify-between gap-4 border-t border-default pt-4"
  >
    <p
      class="text-sm text-muted"
      aria-live="polite"
    >
      {{ t('common.showingRange', { start, end, total, label: label || t('common.results') }) }}
    </p>
    <div class="hidden items-center gap-3 sm:flex">
      <span class="text-sm text-muted">{{ t('common.pageOf', { page, pages }) }}</span>
      <UPagination
        v-model:page="page"
        :total="total"
        :items-per-page="pageSize"
        :disabled="loading"
        :sibling-count="1"
      />
    </div>
    <div class="flex w-full items-center justify-between gap-2 sm:hidden">
      <UButton
        variant="outline"
        color="neutral"
        class="min-h-11"
        :disabled="loading || page <= 1"
        @click="page--"
      >
        {{ t('common.previous') }}
      </UButton>
      <span class="text-sm">{{ t('common.pageOf', { page, pages }) }}</span>
      <UButton
        variant="outline"
        color="neutral"
        class="min-h-11"
        :disabled="loading || page >= pages"
        @click="page++"
      >
        {{ t('common.next') }}
      </UButton>
    </div>
    <UFormField
      :label="t('common.rowsPerPage')"
      orientation="horizontal"
      class="max-sm:w-full max-sm:justify-between"
    >
      <USelect
        v-model="pageSize"
        :items="[10, 25, 50, 100]"
        :disabled="loading"
        :aria-label="t('common.rowsPerPage')"
        class="max-sm:min-h-11"
      />
    </UFormField>
  </nav>
</template>
