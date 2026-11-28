<script setup lang="ts">
const { t } = useI18n()
const pwa = usePWA()
const dismissed = ref(false)

function reload() {
  if (pwa?.updateServiceWorker) {
    pwa.updateServiceWorker()
  }
}

function dismiss() {
  dismissed.value = true
}
</script>

<template>
  <div
    v-if="pwa?.needRefresh && !dismissed"
    class="fixed bottom-4 right-4 z-50 max-w-sm shadow-lg"
    role="alert"
    aria-live="polite"
  >
    <UAlert
      color="primary"
      variant="subtle"
      icon="i-lucide-sparkles"
      :title="t('common.updateAvailable')"
      :description="t('common.updateReady')"
      :actions="[
        { label: t('common.reload'), color: 'primary', variant: 'solid', size: 'xs', onClick: reload },
        { label: t('common.later'), color: 'neutral', variant: 'ghost', size: 'xs', onClick: dismiss }
      ]"
    />
  </div>
</template>
