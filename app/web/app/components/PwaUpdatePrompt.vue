<script setup lang="ts">
defineProps<{ inlineOnMobile?: boolean }>()

const { $hr365Pwa: pwa } = useNuxtApp()
const { t } = useI18n()

const dismissKey = 'hr365_pwa_install_dismissed_at'
const dismissCooldown = 7 * 24 * 60 * 60 * 1000
const installDismissed = ref(true)
const installHelp = ref(false)

onMounted(() => {
  try {
    const dismissedAt = Number(localStorage.getItem(dismissKey))
    installDismissed.value = dismissedAt > 0 && Date.now() - dismissedAt < dismissCooldown
  } catch {
    installDismissed.value = false
  }
})

const showUpdate = computed(() => pwa?.showUpdate)
const showInstall = computed(() => pwa?.canInstall && !installDismissed.value)

async function install() {
  if (!await pwa?.install()) installHelp.value = true
}

function dismissInstall() {
  installDismissed.value = true
  try {
    localStorage.setItem(dismissKey, String(Date.now()))
  } catch {
    // Still hide the banner for the current visit.
  }
}
</script>

<template>
  <div
    v-if="showUpdate || showInstall"
    class="pwa-banner fixed inset-x-4 z-50 rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] shadow-xl sm:inset-x-auto sm:right-4 sm:w-96"
    :class="{ 'pwa-banner--auth': inlineOnMobile }"
    role="region"
    :aria-label="t(showUpdate ? 'pwa.updateTitle' : 'pwa.installTitle')"
    aria-live="polite"
  >
    <UAlert
      v-if="showUpdate"
      color="primary"
      variant="outline"
      icon="i-lucide-download-cloud"
      class="border-0 bg-[var(--people-surface)]"
      :title="t('pwa.updateTitle')"
      :description="t(pwa.updateFailed ? 'pwa.updateFailed' : 'pwa.updateDescription')"
      :actions="[
        { label: t('pwa.reload'), color: 'primary', variant: 'solid', size: 'sm', loading: pwa.updating, onClick: pwa.update },
        { label: t('pwa.later'), color: 'neutral', variant: 'ghost', size: 'sm', disabled: pwa.updating, onClick: pwa.dismissUpdate }
      ]"
    />
    <UAlert
      v-else
      color="primary"
      variant="outline"
      icon="i-lucide-download"
      class="border-0 bg-[var(--people-surface)]"
      :title="t('pwa.installTitle')"
      :description="t(pwa.canPrompt && !installHelp ? 'pwa.installDescription' : pwa.ios ? 'pwa.iosInstallDescription' : 'pwa.browserInstallDescription')"
      :actions="[
        ...(pwa.canPrompt ? [{ label: t('pwa.installAction'), color: 'primary' as const, variant: 'solid' as const, size: 'sm' as const, loading: pwa.installing, onClick: install }] : []),
        { label: t('pwa.notNow'), color: 'neutral', variant: 'ghost', size: 'sm', onClick: dismissInstall }
      ]"
    />
  </div>
</template>

<style scoped>
.pwa-banner {
  bottom: calc(16px + env(safe-area-inset-bottom));
}

@media (max-width: 1023px) {
  .pwa-banner--auth {
    position: static;
    width: 100%;
    margin-block-start: 24px;
  }

  :global(body:has(.platform-mobile-nav)) .pwa-banner {
    bottom: calc(16px + max(72px, 60px + env(safe-area-inset-bottom)));
  }
}
</style>
