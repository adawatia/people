<script setup lang="ts">
const props = withDefaults(defineProps<{
  active?: boolean
  activeCount?: number
  sorts?: { label: string, value: string }[]
  searchPlaceholder?: string
  label?: string
  tableSorted?: boolean
  inset?: boolean
  activeFilters?: { key: string, label: string, value: string, onClear: () => void }[]
}>(), {
  active: false,
  activeCount: 0,
  sorts: () => [],
  searchPlaceholder: 'Search records',
  tableSorted: false,
  inset: false
})
const search = defineModel<string>('search', { default: '' })
const sortBy = defineModel<string>('sortBy', { default: '' })
const sortOrder = defineModel<string>('sortOrder', { default: 'desc' })
const { t } = useI18n()
const emit = defineEmits<{ clear: [] }>()
const slots = useSlots()
const expanded = ref(false)
const searchField = useTemplateRef('searchField')
const { isDesktop } = useIsDesktop()
watch(isDesktop, (desktop) => {
  if (desktop) expanded.value = false
})
const hasAdvanced = computed(() => Boolean(props.sorts.length || slots.default))
const activeLabel = computed(() => t('common.activeFilters', { count: props.activeCount || 1 }))

async function clear() {
  emit('clear')
  expanded.value = false
  await nextTick()
  searchField.value?.focus()
}
</script>

<template>
  <section
    class="list-controls"
    :class="{ 'list-controls--inset': inset }"
    :aria-label="label || t('common.listFilters')"
  >
    <div class="list-controls-toolbar">
      <UFormField
        :label="t('common.search')"
        class="list-controls-search"
      >
        <SearchInput
          ref="searchField"
          v-model="search"
          :placeholder="searchPlaceholder || t('common.searchRecords')"
          autocomplete="off"
          class="w-full"
        />
      </UFormField>
      <UDrawer
        v-if="!isDesktop && hasAdvanced"
        v-model:open="expanded"
        :title="label || t('common.filters')"
        direction="bottom"
        close
        :ui="{ content: 'max-h-[85dvh]', body: 'overflow-y-auto', footer: 'pb-[max(16px,env(safe-area-inset-bottom))]' }"
      >
        <UButton
          icon="i-lucide-sliders-horizontal"
          color="neutral"
          variant="outline"
          :aria-label="t('common.filters')"
        >
          {{ t('common.filters') }}
          <UBadge
            v-if="active"
            size="xs"
            color="primary"
            variant="soft"
          >
            {{ activeCount || 1 }}
          </UBadge>
        </UButton>
        <template #body>
          <div class="list-controls-fields">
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
        </template>
        <template #footer>
          <div class="list-controls-footer">
            <UButton
              color="neutral"
              variant="outline"
              :disabled="!active"
              @click="emit('clear')"
            >
              {{ t('common.resetFilters') }}
            </UButton>
            <UButton @click="expanded = false">
              {{ t('common.close') }}
            </UButton>
          </div>
        </template>
      </UDrawer>
      <div
        v-if="isDesktop"
        class="list-controls-desktop"
      >
        <slot />
        <template v-if="sorts.length && !tableSorted">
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
        </template>
      </div>
      <UButton
        v-if="active"
        icon="i-lucide-rotate-ccw"
        variant="ghost"
        color="neutral"
        :aria-label="t('common.resetFilters')"
        @click="clear"
      >
        <span class="hidden sm:inline">{{ t('common.resetFilters') }}</span>
      </UButton>
    </div>
    <div
      v-if="slots.quick"
      class="list-controls-quick"
      :aria-label="t('common.quickFilters')"
    >
      <slot name="quick" />
    </div>
    <div
      v-if="activeFilters?.length"
      class="list-controls-chips"
      :aria-label="t('common.activeFilters', { count: activeFilters.length })"
    >
      <span class="list-controls-chips-label">{{ t('common.activeFilters', { count: activeFilters.length }) }}</span>
      <UButton
        v-for="filter in activeFilters"
        :key="filter.key"
        class="list-controls-chip"
        color="neutral"
        variant="soft"
        size="xs"
        trailing-icon="i-lucide-x"
        :aria-label="`${t('common.resetFilters')} ${filter.label}: ${filter.value}`"
        @click="filter.onClear"
      >
        <span class="font-medium">{{ filter.label }}:</span> {{ filter.value }}
      </UButton>
    </div>
    <p
      v-if="active"
      class="list-controls-active"
      role="status"
    >
      {{ activeLabel }}
    </p>
  </section>
</template>
