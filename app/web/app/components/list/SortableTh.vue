<script setup lang="ts">
import type { ListSort } from '~/composables/useListState'

const props = withDefaults(defineProps<{
  label: string
  column: string
  align?: 'left' | 'right'
  sort: ListSort
}>(), {
  align: 'left'
})

const emit = defineEmits<{ sort: [sort: ListSort] }>()

const isActive = computed(() => props.sort.column === props.column)
const ariaSort = computed(() => {
  if (!isActive.value) return 'none'
  return props.sort.order === 'asc' ? 'ascending' : 'descending'
})

const icon = computed(() => {
  if (!isActive.value) return 'i-lucide-arrow-up-down'
  return props.sort.order === 'asc' ? 'i-lucide-arrow-up' : 'i-lucide-arrow-down'
})

function toggle() {
  emit('sort', {
    column: props.column,
    order: isActive.value && props.sort.order === 'asc' ? 'desc' : 'asc'
  })
}
</script>

<template>
  <th
    :aria-sort="ariaSort"
    :class="align === 'right' ? 'text-right' : 'text-left'"
  >
    <button
      type="button"
      class="inline-flex items-center gap-1 rounded px-1 py-0.5 -mx-1 transition-colors hover:text-highlighted focus-visible:outline-2 focus-visible:outline-primary"
      :class="[
        isActive ? 'text-highlighted font-semibold' : '',
        align === 'right' ? 'flex-row-reverse' : ''
      ]"
      @click="toggle"
    >
      <span>{{ label }}</span>
      <UIcon
        :name="icon"
        class="size-3.5 shrink-0"
        :class="isActive ? 'text-primary' : 'opacity-45'"
      />
    </button>
  </th>
</template>
