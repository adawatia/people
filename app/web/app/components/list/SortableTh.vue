<script setup lang="ts">
const props = withDefaults(defineProps<{
  label: string
  column: string
  align?: 'left' | 'right'
}>(), {
  align: 'left'
})

const sortBy = defineModel<string>('sortBy', { default: '' })
const sortOrder = defineModel<string>('sortOrder', { default: 'desc' })

const isActive = computed(() => sortBy.value === props.column)
const ariaSort = computed(() => {
  if (!isActive.value) return 'none'
  return sortOrder.value === 'asc' ? 'ascending' : 'descending'
})

const icon = computed(() => {
  if (!isActive.value) return 'i-lucide-arrow-up-down'
  return sortOrder.value === 'asc' ? 'i-lucide-arrow-up' : 'i-lucide-arrow-down'
})

function toggle() {
  if (isActive.value) {
    sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortBy.value = props.column
    sortOrder.value = 'asc'
  }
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
