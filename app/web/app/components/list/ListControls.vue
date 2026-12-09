<script setup lang="ts">
const props = withDefaults(defineProps<{
  active?: boolean
  activeCount?: number
  searchPlaceholder?: string
  searchPlaceholderMobile?: string
  label?: string
  inset?: boolean
  activeFilters?: { key: string, label: string, value: string, onClear: () => void }[]
}>(), {
  active: false,
  activeCount: 0,
  searchPlaceholder: 'Search records',
  inset: false
})
const search = defineModel<string>('search', { default: '' })
const { t } = useI18n()
const emit = defineEmits<{ clear: [] }>()
const slots = useSlots()
const expanded = ref(false)
const searchField = useTemplateRef('searchField')
const { isDesktop } = useIsDesktop()
watch(isDesktop, (desktop) => {
  if (desktop) expanded.value = false
})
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
    :class="{ 'list-controls--inset': inset, 'list-controls--simple': !inset && !slots.default && !slots.quick, 'list-controls--quick-only': !inset && !slots.default && Boolean(slots.quick) }"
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
          :placeholder="(!isDesktop && searchPlaceholderMobile) || searchPlaceholder || t('common.searchRecords')"
          autocomplete="off"
          class="w-full"
        />
      </UFormField>
      <div class="lg:hidden">
        <UDrawer
          v-if="slots.default"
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
      </div>
      <div
        v-if="slots.default"
        class="list-controls-desktop hidden lg:flex"
      >
        <slot />
      </div>
      <UButton
        icon="i-lucide-rotate-ccw"
        variant="ghost"
        color="neutral"
        class="transition-opacity duration-150"
        :class="active ? 'opacity-100' : 'pointer-events-none opacity-0 max-lg:hidden'"
        :tabindex="active ? 0 : -1"
        :aria-hidden="!active"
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
    <span
      v-if="active"
      class="sr-only"
      role="status"
    >
      {{ activeLabel }}
    </span>
  </section>
</template>
