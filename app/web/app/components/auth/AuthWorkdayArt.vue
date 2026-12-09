<script setup lang="ts">
import scene from './workday-scene.svg?raw'

const art = useTemplateRef('art')
const paused = ref(false)
const visible = ref(false)
const pageVisible = ref(true)
let observer: IntersectionObserver | undefined
const active = computed(() => visible.value && pageVisible.value && !paused.value)

function updateVisibility() {
  pageVisible.value = !document.hidden
}

onMounted(() => {
  observer = new IntersectionObserver(([entry]) => {
    visible.value = Boolean(entry?.isIntersecting)
  })
  if (art.value) observer.observe(art.value)
  document.addEventListener('visibilitychange', updateVisibility)
  updateVisibility()
})

onBeforeUnmount(() => {
  observer?.disconnect()
  document.removeEventListener('visibilitychange', updateVisibility)
})
</script>

<template>
  <figure
    ref="art"
    class="auth-art"
    :class="{ 'auth-art--playing': active }"
    aria-label="An HR workday desk with people records, an attendance clock and a leave calendar"
  >
    <!-- Trusted, local SVG; its static geometry is built once, outside the render loop. -->
    <!-- eslint-disable vue/no-v-html -->
    <div
      class="workday-illustration"
      v-html="scene"
    />
    <!-- eslint-enable vue/no-v-html -->
    <button
      class="workday-motion-toggle"
      type="button"
      :aria-label="paused ? 'Play illustration' : 'Pause illustration'"
      :aria-pressed="paused"
      @click="paused = !paused"
    >
      <UIcon
        :name="paused ? 'i-lucide-play' : 'i-lucide-pause'"
        class="size-3"
      />
    </button>
  </figure>
</template>
