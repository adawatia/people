<script setup lang="ts">
defineProps<{ active: string, label: string }>()
</script>

<template>
  <div
    data-page-tabs
    role="group"
    :aria-label="label"
    class="min-w-0 max-w-full border-b border-[var(--people-border)]"
  >
    <slot />
  </div>
</template>
