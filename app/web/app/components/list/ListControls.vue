<script setup lang="ts">
const props = withDefaults(defineProps<{
  active?: boolean
  activeCount?: number
  sorts?: { label: string, value: string }[]
  searchPlaceholder?: string
  label?: string
  tableSorted?: boolean
}>(), {
  active: false,
  activeCount: 0,
  sorts: () => [],
  searchPlaceholder: 'Search records',
  tableSorted: false
})
const search = defineModel<string>('search', { default: '' })
const sortBy = defineModel<string>('sortBy', { default: '' })
const sortOrder = defineModel<string>('sortOrder', { default: 'desc' })
const { t } = useI18n()
const emit = defineEmits<{ clear: [] }>()
const slots = useSlots()
const expanded = ref(false)
const searchField = useTemplateRef('searchField')
const panelId = `list-filters-${useId()}`
const hasAdvanced = computed(() => Boolean(props.sorts.length || slots.default))
const activeLabel = computed(() => t('common.activeFilters', { count: props.activeCount || 1 }))

watch(() => props.active, (active) => {
  if (active && hasAdvanced.value) expanded.value = true
})

async function clear() {
  emit('clear')
  expanded.value = false
  await nextTick()
  searchField.value?.focus()
}
</script>

<template>
  <section
    class="people-card my-3.5 overflow-hidden"
    :aria-label="t('common.listFilters')"
  >
    <div
      v-if="label || active || hasAdvanced"
      class="flex flex-wrap items-center justify-between gap-2.5 border-b border-[var(--people-border)] px-4 py-2.5 lg:hidden"
    >
      <div class="flex min-w-0 items-center gap-2">
        <span class="grid size-7 shrink-0 place-items-center rounded-lg bg-[var(--people-forest)] text-[var(--people-forest-ink)]">
          <UIcon
            name="i-lucide-list-filter"
            class="size-3.5"
          />
        </span>
        <p class="min-w-0 truncate text-sm font-semibold">
          {{ label || t('common.filters') }}
        </p>
        <UBadge
          v-if="active"
          color="primary"
          variant="soft"
          size="xs"
        >
          {{ activeLabel }}
        </UBadge>
      </div>
      <div class="flex shrink-0 items-center gap-1.5">
        <UButton
          v-if="active"
          icon="i-lucide-rotate-ccw"
          variant="ghost"
          color="neutral"
          size="sm"
          class="min-h-11"
          @click="clear"
        >
          {{ t('common.resetFilters') }}
        </UButton>
        <UButton
          v-if="hasAdvanced"
          class="min-h-11 shrink-0"
          :color="expanded ? 'primary' : 'neutral'"
          :variant="expanded ? 'soft' : 'outline'"
          :icon="expanded ? 'i-lucide-chevron-up' : 'i-lucide-sliders-horizontal'"
          :aria-expanded="expanded"
          :aria-controls="panelId"
          @click="expanded = !expanded"
        >
          {{ expanded ? t('common.hide') : t('common.filters') }}
          <UBadge
            v-if="active && !expanded"
            color="primary"
            variant="solid"
            size="xs"
            class="ml-1"
          >
            {{ activeCount || 1 }}
          </UBadge>
        </UButton>
      </div>
    </div>

    <div class="p-3.5 sm:px-4 sm:py-3">
      <div class="flex flex-col gap-2.5 lg:flex-row lg:flex-wrap lg:items-end lg:gap-2.5">
        <UFormField
          :label="t('common.search')"
          class="min-w-0 flex-1 lg:max-w-xs xl:max-w-sm"
          :ui="{ label: 'lg:text-[11px] lg:font-semibold lg:uppercase lg:tracking-wider lg:text-muted' }"
        >
          <SearchInput
            ref="searchField"
            v-model="search"
            :placeholder="searchPlaceholder || t('common.searchRecords')"
            autocomplete="off"
            class="w-full"
          />
        </UFormField>

        <div
          v-if="slots.default"
          class="hidden lg:flex lg:min-w-0 lg:flex-1 lg:flex-wrap lg:items-end lg:gap-2.5 [&_label]:text-[11px] [&_label]:font-semibold [&_label]:uppercase [&_label]:tracking-wider [&_label]:text-muted [&>*]:min-w-[9.5rem] [&>*]:flex-1 [&>*]:max-w-[14rem]"
        >
          <slot />
        </div>

        <div
          v-if="sorts.length && !tableSorted"
          class="hidden lg:grid lg:w-72 lg:shrink-0 lg:grid-cols-2 lg:gap-2.5 [&_label]:text-[11px] [&_label]:font-semibold [&_label]:uppercase [&_label]:tracking-wider [&_label]:text-muted"
        >
          <UFormField :label="t('common.sortBy')">
            <USelect
              v-model="sortBy"
              :items="sorts"
              :placeholder="t('common.defaultOrder')"
              :aria-label="t('common.sortBy')"
              class="w-full"
            />
          </UFormField>
          <UFormField :label="t('common.order')">
            <USelect
              v-model="sortOrder"
              :items="[{ label: t('common.descending'), value: 'desc' }, { label: t('common.ascending'), value: 'asc' }]"
              :aria-label="t('common.sortOrder')"
              class="w-full"
            />
          </UFormField>
        </div>

        <div
          v-if="active"
          class="hidden lg:flex lg:shrink-0 lg:items-center lg:gap-2"
        >
          <UButton
            icon="i-lucide-rotate-ccw"
            variant="ghost"
            color="neutral"
            size="sm"
            @click="clear"
          >
            {{ t('common.resetFilters') }}
          </UButton>
        </div>
      </div>

      <div
        v-if="slots.quick"
        class="mt-2.5 flex flex-wrap items-center gap-1.5"
        :aria-label="t('common.quickFilters')"
      >
        <slot name="quick" />
      </div>

      <div
        v-if="hasAdvanced"
        :id="panelId"
        class="mt-3 gap-3 border-t border-[var(--people-border)] pt-3 sm:grid-cols-2 lg:hidden"
        :class="expanded ? 'grid' : 'hidden'"
      >
        <slot />
        <UFormField
          v-if="sorts.length"
          :label="t('common.sortBy')"
        >
          <USelect
            v-model="sortBy"
            :items="sorts"
            :placeholder="t('common.defaultOrder')"
            :aria-label="t('common.sortBy')"
            class="w-full"
          />
        </UFormField>
        <UFormField
          v-if="sorts.length"
          :label="t('common.order')"
        >
          <USelect
            v-model="sortOrder"
            :items="[{ label: t('common.descending'), value: 'desc' }, { label: t('common.ascending'), value: 'asc' }]"
            :aria-label="t('common.sortOrder')"
            class="w-full"
          />
        </UFormField>
      </div>
    </div>
  </section>
</template>
