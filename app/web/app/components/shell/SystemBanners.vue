<script setup lang="ts">
const auth = useAuth()
const api = useHrmsApi()
const workspace = useWorkspace()
const { t } = useI18n()

const MFA_BANNER_DISMISS_KEY = 'hr365_mfa_banner_dismissed_at'
const MFA_BANNER_COOLDOWN_MS = 14 * 24 * 60 * 60 * 1000

const isOnline = ref(true)
const reconnected = ref(false)
const mfaBannerDismissed = ref(true)
const mfaEnabled = ref(true)
const mfaExpanded = ref(false)

let reconnectTimer: ReturnType<typeof setTimeout> | undefined

onMounted(async () => {
  isOnline.value = navigator.onLine
  mfaExpanded.value = window.matchMedia('(min-width: 640px)').matches
  try {
    const raw = localStorage.getItem(MFA_BANNER_DISMISS_KEY)
    if (!raw) {
      mfaBannerDismissed.value = false
    } else {
      const ts = Number(raw)
      mfaBannerDismissed.value = Number.isFinite(ts) && Date.now() - ts < MFA_BANNER_COOLDOWN_MS
    }
  } catch {
    mfaBannerDismissed.value = false
  }

  const onOffline = () => {
    isOnline.value = false
    reconnected.value = false
    if (reconnectTimer) clearTimeout(reconnectTimer)
  }
  const onOnline = () => {
    isOnline.value = true
    reconnected.value = true
    if (reconnectTimer) clearTimeout(reconnectTimer)
    reconnectTimer = setTimeout(() => {
      reconnected.value = false
    }, 4000)
  }

  window.addEventListener('offline', onOffline)
  window.addEventListener('online', onOnline)

  onBeforeUnmount(() => {
    window.removeEventListener('offline', onOffline)
    window.removeEventListener('online', onOnline)
    if (reconnectTimer) clearTimeout(reconnectTimer)
  })

  if (!mfaBannerDismissed.value && auth.user.value) {
    try {
      const status = await api.request<{ enabled: boolean }>('auth/mfa/status')
      mfaEnabled.value = status.enabled
    } catch {
      mfaEnabled.value = true
    }
  }
})

const showMfaBanner = computed(() => Boolean(
  auth.user.value
  && !mfaEnabled.value
  && !mfaBannerDismissed.value
))

function dismissMfaBanner() {
  mfaBannerDismissed.value = true
  try {
    localStorage.setItem(MFA_BANNER_DISMISS_KEY, String(Date.now()))
  } catch {
    // Ignore storage access errors
  }
}
</script>

<template>
  <ClientOnly>
    <div
      v-if="!isOnline || reconnected || showMfaBanner"
      class="mb-4 space-y-2.5"
      role="region"
      :aria-label="t('banners.regionLabel')"
    >
      <UAlert
        v-if="!isOnline"
        color="warning"
        variant="soft"
        icon="i-lucide-wifi-off"
        :title="t('banners.offlineTitle')"
        :description="t('banners.offlineDescription')"
      />

      <UAlert
        v-else-if="reconnected"
        color="success"
        variant="soft"
        icon="i-lucide-wifi"
        :title="t('banners.onlineTitle')"
      />

      <details
        v-if="showMfaBanner"
        class="workforce-banner rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] p-4 text-[var(--people-text)]"
        :open="mfaExpanded"
        @toggle="mfaExpanded = ($event.currentTarget as HTMLDetailsElement).open"
      >
        <summary class="flex min-h-11 list-none items-center gap-2">
          <UIcon
            name="i-lucide-shield-alert"
            class="size-5 shrink-0 text-[var(--ui-primary)]"
          />
          <span>{{ t('banners.mfaTitle') }}</span>
        </summary>
        <p>{{ t('banners.mfaDescription') }}</p>
        <div class="workforce-banner-actions">
          <UButton
            :to="workspace.link('/settings')"
            color="primary"
            variant="soft"
            size="sm"
          >
            {{ t('banners.reviewSecurity') }}
          </UButton>
          <UButton
            color="neutral"
            variant="ghost"
            size="sm"
            @click="dismissMfaBanner"
          >
            {{ t('banners.dismiss') }}
          </UButton>
        </div>
      </details>
    </div>
  </ClientOnly>
</template>
