<script setup lang="ts">
const { $hr365Pwa: pwa } = useNuxtApp()
const { t } = useI18n()
const showHelp = ref(false)

async function install() {
  if (!await pwa?.install()) showHelp.value = true
}
</script>

<template>
  <div v-if="pwa?.canInstall">
    <UButton
      icon="i-lucide-download"
      color="neutral"
      variant="outline"
      :loading="pwa.installing"
      :aria-expanded="pwa.canPrompt ? undefined : showHelp"
      @click="showHelp ? showHelp = false : install()"
    >
      {{ t('pwa.installAction') }}
    </UButton>
    <p
      v-if="showHelp"
      class="mt-2 max-w-64 text-sm text-muted"
      role="status"
    >
      {{ t(pwa.ios ? 'pwa.iosInstallDescription' : 'pwa.browserInstallDescription') }}
    </p>
  </div>
</template>
