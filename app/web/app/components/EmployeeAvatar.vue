<script setup lang="ts">
const props = withDefaults(defineProps<{
  src?: string | null
  name?: string | null
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl' | '2xl' | '3xl'
}>(), {
  src: null,
  name: '',
  size: 'md'
})

const initials = computed(() => {
  const parts = (props.name || '').trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  if (parts.length === 1) return parts[0]!.slice(0, 2).toUpperCase()
  return `${parts[0]![0] || ''}${parts[parts.length - 1]![0] || ''}`.toUpperCase()
})

const normalizedSrc = computed(() => props.src?.trim() || undefined)

const loadFailed = ref(false)
watch(normalizedSrc, () => {
  loadFailed.value = false
})
</script>

<template>
  <UAvatar
    :src="loadFailed ? undefined : normalizedSrc"
    :alt="name || initials"
    :text="initials"
    :size="size"
    :ui="{ image: 'object-cover' }"
    @error="loadFailed = true"
  />
</template>
