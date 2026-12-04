<script setup lang="ts">
const props = defineProps<{ active: string, label: string }>()
const group = useTemplateRef<HTMLElement>('group')

function revealSelection() {
  const container = group.value
  const selected = container?.querySelector<HTMLElement>('[aria-pressed="true"]')
  if (!container || !selected) return
  const bounds = container.getBoundingClientRect()
  const item = selected.getBoundingClientRect()
  if (item.left < bounds.left) container.scrollLeft += item.left - bounds.left
  else if (item.right > bounds.right) container.scrollLeft += item.right - bounds.right
}

onMounted(revealSelection)
watch(() => props.active, revealSelection, { flush: 'post' })
</script>

<template>
  <div
    ref="group"
    data-page-tabs
    role="group"
    :aria-label="label"
    class="flex min-w-0 max-w-full gap-2 overflow-x-auto border-b border-[var(--people-border)]"
  >
    <slot />
  </div>
</template>
