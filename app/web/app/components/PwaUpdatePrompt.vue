<script setup lang="ts">
const pwa = usePWA()
const { t } = useI18n()

const DISMISS_KEY = 'hr365_pwa_install_dismissed_at'
const DISMISS_COOLDOWN_MS = 7 * 24 * 60 * 60 * 1000

const updateDismissed = ref(false)
const reloading = ref(false)
const installDismissed = ref(false)
const installing = ref(false)
const isIosSafari = ref(false)

onMounted(() => {
  try {
    const raw = localStorage.getItem(DISMISS_KEY)
    if (raw) {
      const ts = Number(raw)
      if (Number.isFinite(ts) && Date.now() - ts < DISMISS_COOLDOWN_MS) {
        installDismissed.value = true
      }
    }
  } catch {
    // Ignore storage access errors in restricted contexts
  }

  const ua = navigator.userAgent
  const ios = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  const safari = /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS|OPiOS/.test(ua)
  const standalone = window.matchMedia('(display-mode: standalone)').matches || Boolean((navigator as { standalone?: boolean }).standalone)
  isIosSafari.value = ios && safari && !standalone
})

const showUpdatePrompt = computed(() => Boolean(pwa?.needRefresh && !updateDismissed.value))
const showNativeInstall = computed(() => Boolean(
  !showUpdatePrompt.value
  && pwa?.showInstallPrompt
  && !pwa?.isPWAInstalled
  && !installDismissed.value
))
const showIosInstall = computed(() => Boolean(
  !showUpdatePrompt.value
  && !showNativeInstall.value
  && isIosSafari.value
  && !pwa?.isPWAInstalled
  && !installDismissed.value
))

async function reload() {
  if (!pwa?.updateServiceWorker || reloading.value) return
  reloading.value = true
  try {
    await pwa.updateServiceWorker(true)
  } finally {
    reloading.value = false
  }
}

function dismissUpdate() {
  updateDismissed.value = true
}

async function installApp() {
  if (!pwa?.install || installing.value) return
  installing.value = true
  try {
    await pwa.install()
  } finally {
    installing.value = false
  }
}

function dismissInstall() {
  installDismissed.value = true
  try {
    localStorage.setItem(DISMISS_KEY, String(Date.now()))
  } catch {
    // Ignore storage access errors
  }
  pwa?.cancelInstall?.()
}
</script>

<template>
  <div
    v-if="showUpdatePrompt"
    class="fixed inset-x-4 bottom-4 z-50 rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] shadow-xl sm:inset-x-auto sm:right-4 sm:w-96"
    role="alert"
    aria-live="polite"
  >
    <UAlert
      color="primary"
      variant="outline"
      icon="i-lucide-sparkles"
      class="border-0 bg-[var(--people-surface)]"
      :title="t('pwa.updateTitle')"
      :description="t('pwa.updateDescription')"
      :actions="[
        { label: t('pwa.reload'), color: 'primary', variant: 'solid', size: 'xs', loading: reloading, onClick: reload },
        { label: t('pwa.later'), color: 'neutral', variant: 'ghost', size: 'xs', onClick: dismissUpdate }
      ]"
    />
  </div>

  <div
    v-else-if="showNativeInstall"
    class="fixed inset-x-4 bottom-4 z-50 rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] shadow-xl sm:inset-x-auto sm:right-4 sm:w-96"
    role="region"
    :aria-label="t('pwa.installTitle')"
  >
    <UAlert
      color="primary"
      variant="outline"
      icon="i-lucide-download"
      class="border-0 bg-[var(--people-surface)]"
      :title="t('pwa.installTitle')"
      :description="t('pwa.installDescription')"
      :actions="[
        { label: t('pwa.installAction'), color: 'primary', variant: 'solid', size: 'xs', loading: installing, onClick: installApp },
        { label: t('pwa.notNow'), color: 'neutral', variant: 'ghost', size: 'xs', onClick: dismissInstall }
      ]"
    />
  </div>

  <div
    v-else-if="showIosInstall"
    class="fixed inset-x-4 bottom-4 z-50 rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] shadow-xl sm:inset-x-auto sm:right-4 sm:w-96"
    role="region"
    :aria-label="t('pwa.installTitle')"
  >
    <UAlert
      color="neutral"
      variant="outline"
      icon="i-lucide-smartphone"
      class="border-0 bg-[var(--people-surface)]"
      :title="t('pwa.installTitle')"
      :description="t('pwa.iosInstallDescription')"
      :actions="[
        { label: t('pwa.notNow'), color: 'neutral', variant: 'ghost', size: 'xs', onClick: dismissInstall }
      ]"
    />
  </div>
</template>
