<script setup lang="ts">
import type { MfaEnrollment, MfaRecoveryCodes, MfaStatus, SessionSummary } from '#shared/types/auth'

const auth = useAuth()
const api = useHrmsApi()
const toast = useToast()
const route = useRoute()
const { t, locale, setLocale } = useI18n()
const isTechnicalAdmin = computed(() => Boolean(auth.user.value?.is_superuser))
const pageTitle = computed(() => isTechnicalAdmin.value ? t('nav.systemAdministration') : t('settings.title'))
useSeoMeta({ title: () => pageTitle.value })

const username = ref(auth.user.value?.username || '')
const usernamePassword = ref('')
const currentPassword = ref('')
const newPassword = ref('')
const savingUsername = ref(false)
const usernameError = ref('')
const savingPassword = ref(false)
const passwordError = ref('')
/** Set when HR/ERP issued a temporary password, or login redirected here. */
const passwordChangeRequired = computed(() => auth.mustChangePassword.value || route.query['change-password'] === '1')

const message = (error: unknown) => (error as { data?: { detail?: string, statusMessage?: string } }).data?.detail || (error as { data?: { statusMessage?: string } }).data?.statusMessage || t('settings.saveErrorFallback')

async function saveUsername() {
  if (savingUsername.value) return
  usernameError.value = ''
  if (!usernamePassword.value) {
    usernameError.value = t('settings.username.passwordRequired')
    toast.add({ title: t('settings.username.passwordRequiredTitle'), description: t('settings.username.passwordRequiredDesc'), color: 'error' })
    return
  }
  savingUsername.value = true
  try {
    const result = await api.request<{ username: string }>('auth/super-admin/username', {
      method: 'PATCH',
      body: { username: username.value.trim(), current_password: usernamePassword.value }
    })
    if (auth.user.value) auth.user.value.username = result.username
    usernamePassword.value = ''
    toast.add({ title: t('settings.username.updated'), color: 'success' })
  } catch (error) {
    usernameError.value = message(error)
    toast.add({ title: t('settings.username.updateError'), description: message(error), color: 'error' })
  } finally {
    savingUsername.value = false
  }
}

/**
 * Changing a password ends every session server-side, including this one, so
 * the only honest next step is a fresh sign-in. (A stolen token cannot survive
 * the remediation.)
 */
async function savePassword() {
  if (savingPassword.value) return
  passwordError.value = ''
  savingPassword.value = true
  try {
    await api.request('auth/change-password', { method: 'POST', body: { current_password: currentPassword.value, new_password: newPassword.value } })
    currentPassword.value = ''
    newPassword.value = ''
    const redirectTarget = isTechnicalAdmin.value ? '/admin/login?notice=password-changed' : '/login?notice=password-changed'
    auth.clear()
    await navigateTo(redirectTarget)
  } catch (error) {
    passwordError.value = message(error)
    toast.add({ title: t('settings.password.updateError'), description: message(error), color: 'error' })
  } finally {
    savingPassword.value = false
  }
}

// ── MFA ──────────────────────────────────────────────────────────────────────
const { isDesktop } = useIsDesktop()
const mfaStatus = ref<MfaStatus | null>(null)
const loadingMfa = ref(true)
const mfaStatusError = ref('')
const mfaActionError = ref('')
const mfaPassword = ref('')
const mfaCode = ref('')
const pendingEnrollment = ref<MfaEnrollment | null>(null)
const busyMfa = ref(false)
// Newly regenerated codes, kept only until the page is left: the server stores
// hashes, so this is the one and only time they can be shown.
const regeneratedCodes = ref<string[]>([])
const busyCodes = ref(false)

async function loadMfaStatus() {
  loadingMfa.value = true
  mfaStatusError.value = ''
  try {
    mfaStatus.value = await api.request<MfaStatus>('auth/mfa/status')
  } catch (error) {
    mfaStatusError.value = message(error)
  } finally {
    loadingMfa.value = false
  }
}

/** Step 1 of enrolment: issue a secret (password re-verified server-side). */
async function startEnrollment() {
  if (busyMfa.value || busyCodes.value) return
  if (!isDesktop.value) {
    toast.add({
      title: t('settings.mfa.desktopRequiredTitle'),
      description: t('settings.mfa.desktopRequiredToastDesc'),
      color: 'warning'
    })
    return
  }
  mfaActionError.value = ''
  busyMfa.value = true
  try {
    pendingEnrollment.value = await api.request<MfaEnrollment>('auth/mfa/reset', {
      method: 'POST',
      body: { current_password: mfaPassword.value }
    })
    mfaCode.value = ''
  } catch (error) {
    mfaActionError.value = message(error)
    toast.add({ title: t('settings.mfa.startError'), description: message(error), color: 'error' })
  } finally {
    busyMfa.value = false
  }
}

async function regenerateRecoveryCodes() {
  if (busyCodes.value || busyMfa.value) return
  mfaActionError.value = ''
  busyCodes.value = true
  try {
    const result = await api.request<MfaRecoveryCodes>('auth/mfa/recovery/regenerate', {
      method: 'POST',
      body: { current_password: mfaPassword.value }
    })
    regeneratedCodes.value = result.recovery_codes
    mfaPassword.value = ''
    await loadMfaStatus()
    toast.add({ title: t('settings.mfa.codesIssued'), description: t('settings.mfa.codesIssuedDesc'), color: 'success' })
  } catch (error) {
    mfaActionError.value = message(error)
    toast.add({ title: t('settings.mfa.codesError'), description: message(error), color: 'error' })
  } finally {
    busyCodes.value = false
  }
}

/** Step 2: prove possession of the secret — only then is MFA enabled. */
async function confirmEnrollment() {
  if (busyMfa.value || busyCodes.value) return
  mfaActionError.value = ''
  busyMfa.value = true
  try {
    mfaStatus.value = await api.request<MfaStatus>('auth/mfa/confirm', {
      method: 'POST',
      body: { current_password: mfaPassword.value, code: mfaCode.value.trim() }
    })
    pendingEnrollment.value = null
    mfaPassword.value = ''
    mfaCode.value = ''
    toast.add({ title: t('settings.mfa.enabledToast'), description: t('settings.mfa.enabledToastDesc'), color: 'success' })
  } catch (error) {
    mfaActionError.value = message(error)
    toast.add({ title: t('settings.mfa.codeRejected'), description: message(error), color: 'error' })
  } finally {
    busyMfa.value = false
  }
}

async function disableMfa() {
  if (busyMfa.value || busyCodes.value) return
  mfaActionError.value = ''
  busyMfa.value = true
  try {
    await api.request('auth/mfa/disable', { method: 'POST', body: { current_password: mfaPassword.value } })
    mfaPassword.value = ''
    await loadMfaStatus()
    toast.add({ title: t('settings.mfa.disabledToast'), color: 'success' })
  } catch (error) {
    mfaActionError.value = message(error)
    toast.add({ title: t('settings.mfa.disableError'), description: message(error), color: 'error' })
  } finally {
    busyMfa.value = false
  }
}

// ── Signed-in devices ────────────────────────────────────────────────────────
const sessions = ref<SessionSummary[]>([])
const loadingSessions = ref(true)
const sessionsError = ref('')
const revokingSession = ref<number | 'all' | null>(null)

async function loadSessions() {
  loadingSessions.value = true
  sessionsError.value = ''
  try {
    sessions.value = await api.request<SessionSummary[]>('auth/sessions')
  } catch (error) {
    sessionsError.value = message(error)
  } finally {
    loadingSessions.value = false
  }
}

async function revokeSession(id: number) {
  if (revokingSession.value !== null) return
  revokingSession.value = id
  try {
    await api.request(`auth/sessions/${id}`, { method: 'DELETE' })
    await loadSessions()
    toast.add({ title: t('settings.sessions.revoked'), color: 'success' })
  } catch (error) {
    toast.add({ title: t('settings.sessions.revokeError'), description: message(error), color: 'error' })
  } finally {
    revokingSession.value = null
  }
}

async function revokeAllSessions() {
  if (revokingSession.value !== null) return
  revokingSession.value = 'all'
  try {
    await api.request('auth/sessions', { method: 'DELETE' })
    auth.clear()
    await navigateTo('/login')
  } catch (error) {
    toast.add({ title: t('settings.sessions.revokeAllError'), description: message(error), color: 'error' })
  } finally {
    revokingSession.value = null
  }
}

const deviceLabel = (session: SessionSummary) => formatDeviceLabel(session.user_agent)
const shortTime = (value: string | null | undefined) => value ? new Date(value).toLocaleString(locale.value === 'hi' ? 'hi-IN' : 'en-IN') : '—'

onMounted(async () => {
  await Promise.all([loadSessions(), loadMfaStatus()])
})
</script>

<template>
  <div
    class="people-page space-y-6"
    :class="isTechnicalAdmin ? 'max-w-6xl' : 'max-w-3xl'"
  >
    <div>
      <h1 class="mt-1 text-2xl font-semibold tracking-tight">
        {{ pageTitle }}
      </h1>
      <p class="mt-2 text-sm text-muted">
        {{ isTechnicalAdmin ? t('settings.technicalSubtitle') : t('settings.subtitle') }}
      </p>
    </div>
    <UAlert
      v-if="passwordChangeRequired"
      color="warning"
      variant="soft"
      icon="i-lucide-key-round"
      :title="t('settings.tempPasswordTitle')"
      :description="t('settings.tempPasswordDesc')"
    />
    <UAlert
      v-if="isTechnicalAdmin"
      color="info"
      variant="soft"
      icon="i-lucide-shield-check"
      :title="t('settings.techAccountTitle')"
      :description="t('settings.techAccountDesc')"
    />

    <section class="people-card overflow-hidden">
      <div class="grid divide-y divide-[var(--people-border)] sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        <div class="p-5">
          <UIcon
            name="i-lucide-key-round"
            class="size-5 text-primary"
          />
          <p class="mt-3 text-sm font-semibold">
            {{ t('settings.cards.passwordTitle') }}
          </p>
          <p class="mt-1 text-xs leading-5 text-muted">
            {{ t('settings.cards.passwordDesc') }}
          </p>
        </div>
        <div class="p-5">
          <UIcon
            :name="mfaStatus?.enabled ? 'i-lucide-shield-check' : 'i-lucide-shield-alert'"
            class="size-5 text-primary"
          />
          <p class="mt-3 text-sm font-semibold">
            {{ mfaStatus?.enabled ? t('settings.cards.mfaOnTitle') : t('settings.cards.mfaOffTitle') }}
          </p>
          <p class="mt-1 text-xs leading-5 text-muted">
            {{ mfaStatus?.enabled ? t('settings.cards.mfaOnDesc') : t('settings.cards.mfaOffDesc') }}
          </p>
        </div>
        <div class="p-5">
          <UIcon
            name="i-lucide-monitor-smartphone"
            class="size-5 text-primary"
          />
          <p class="mt-3 text-sm font-semibold">
            {{ t('settings.cards.devicesTitle', { count: sessions.length }) }}
          </p>
          <p class="mt-1 text-xs leading-5 text-muted">
            {{ t('settings.cards.devicesDesc') }}
          </p>
        </div>
      </div>
    </section>

    <section class="people-card space-y-4 p-5 sm:p-6">
      <div>
        <h2 class="text-base font-semibold">
          {{ t('settings.language.title') }}
        </h2>
        <p class="mt-1 text-sm text-muted">
          {{ t('settings.language.description') }}
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <UButton
          v-for="item in [{ code: 'en', label: 'English' }, { code: 'hi', label: 'हिन्दी' }]"
          :key="item.code"
          :variant="locale === item.code ? 'soft' : 'outline'"
          :color="locale === item.code ? 'primary' : 'neutral'"
          size="sm"
          @click="setLocale(item.code as 'en' | 'hi')"
        >
          {{ item.label }}
        </UButton>
      </div>
    </section>

    <section
      v-if="isTechnicalAdmin"
      class="space-y-4"
    >
      <div>
        <h2 class="text-lg font-semibold">
          {{ t('settings.workforceAdmin.title') }}
        </h2>
        <p class="mt-1 text-sm text-muted">
          {{ t('settings.workforceAdmin.description') }}
        </p>
      </div>
      <TechnicalAccountAdministration />
    </section>

    <section
      v-if="isTechnicalAdmin"
      class="people-card space-y-5 p-5 sm:p-6"
    >
      <div>
        <h3 class="font-semibold">
          {{ t('settings.username.title') }}
        </h3><p class="mt-1 text-sm text-muted">
          {{ t('settings.username.description') }}
        </p>
      </div>
      <UFormField
        :label="t('settings.username.title')"
        name="username"
        :hint="t('settings.username.hint')"
      >
        <UInput
          v-model="username"
          :aria-invalid="Boolean(usernameError)"
          aria-describedby="username-save-error"
          class="w-full max-w-md"
          icon="i-lucide-user-round-cog"
          :placeholder="t('settings.username.placeholder')"
          autocomplete="username"
        />
      </UFormField>
      <UFormField
        :label="t('settings.password.currentLabel')"
        name="username-password"
      >
        <AuthPasswordInput
          v-model="usernamePassword"
          :aria-invalid="Boolean(usernameError)"
          aria-describedby="username-save-error"
          class="w-full max-w-md"

          icon="i-lucide-lock-keyhole"
          autocomplete="current-password"
          :placeholder="t('settings.password.confirmPlaceholder')"
        />
      </UFormField>
      <p
        v-if="usernameError"
        id="username-save-error"
        class="text-sm text-error"
        role="alert"
      >
        {{ usernameError }}
      </p>
      <UButton
        :loading="savingUsername"
        :disabled="savingUsername"
        icon="i-lucide-save"
        @click="saveUsername"
      >
        {{ t('settings.username.save') }}
      </UButton>
    </section>

    <section class="people-card space-y-5 p-5 sm:p-6">
      <div>
        <h3 class="font-semibold">
          {{ t('settings.password.sectionTitle') }}
        </h3><p class="mt-1 text-sm text-muted">
          {{ t('settings.password.sectionDesc') }}
        </p>
      </div>
      <div class="grid gap-5 sm:grid-cols-2">
        <div>
          <label
            for="current-password"
            class="text-sm font-medium"
          >{{ t('settings.password.currentLabel') }}</label>
          <AuthPasswordInput
            id="current-password"
            v-model="currentPassword"
            aria-describedby="password-save-error"
            class="mt-2 w-full"

            icon="i-lucide-lock-keyhole"
            autocomplete="current-password"
          />
        </div>
        <div>
          <label
            for="new-password"
            class="text-sm font-medium"
          >{{ t('settings.password.newLabel') }}</label>
          <AuthPasswordInput
            id="new-password"
            v-model="newPassword"
            class="mt-2 w-full"

            icon="i-lucide-key-round"
            autocomplete="new-password"
            aria-describedby="new-password-help password-save-error"
          />
          <p
            id="new-password-help"
            class="mt-2 text-xs leading-5 text-muted"
          >
            {{ t('settings.password.helpText') }}
          </p>
        </div>
      </div>
      <UAlert
        color="info"
        variant="soft"
        icon="i-lucide-info"
        :description="t('settings.password.signOutNotice')"
      />
      <p
        v-if="passwordError"
        id="password-save-error"
        class="text-sm text-error"
        role="alert"
      >
        {{ passwordError }}
      </p>
      <UButton
        :loading="savingPassword"
        :disabled="savingPassword"
        icon="i-lucide-key-round"
        @click="savePassword"
      >
        {{ t('settings.password.changeButton') }}
      </UButton>
    </section>

    <section class="people-card space-y-5 p-5 sm:p-6">
      <div>
        <h3 class="font-semibold">
          {{ t('settings.mfa.sectionTitle') }}
        </h3>
        <p class="mt-1 text-sm text-muted">
          {{ t('settings.mfa.sectionDesc') }}
        </p>
      </div>
      <p
        v-if="loadingMfa"
        role="status"
        class="text-sm text-muted"
      >
        {{ t('settings.mfa.loading') }}
      </p>
      <UAlert
        v-if="mfaStatusError"
        color="error"
        :title="t('settings.mfa.statusLoadError')"
        :description="mfaStatusError"
        :actions="[{ label: t('common.retry'), onClick: loadMfaStatus }]"
      />
      <UAlert
        v-if="mfaActionError"
        color="error"
        :title="t('settings.mfa.actionErrorTitle')"
        :description="mfaActionError"
        role="alert"
      />
      <UAlert
        v-if="mfaStatus"
        :color="mfaStatus?.enabled ? 'success' : 'warning'"
        variant="soft"
        :icon="mfaStatus?.enabled ? 'i-lucide-shield-check' : 'i-lucide-triangle-alert'"
        :title="mfaStatus?.replacement_pending
          ? t('settings.mfa.statusReplacement')
          : (mfaStatus?.enabled ? t('settings.mfa.statusEnabled') : t('settings.mfa.statusNotSetUp'))"
        :description="mfaStatus?.replacement_pending
          ? t('settings.mfa.replacementDesc', { count: mfaStatus.recovery_codes_remaining })
          : (mfaStatus?.enabled
            ? t('settings.mfa.enabledDesc', { time: shortTime(mfaStatus.enrolled_at), count: mfaStatus.recovery_codes_remaining })
            : t('settings.mfa.disabledDesc'))"
      />

      <template v-if="pendingEnrollment">
        <UAlert
          v-if="pendingEnrollment.replacing_existing"
          color="info"
          variant="soft"
          icon="i-lucide-info"
          :title="t('settings.mfa.currentWorksTitle')"
          :description="t('settings.mfa.currentWorksDesc')"
        />
        <UAlert
          v-if="!isDesktop"
          color="warning"
          variant="soft"
          icon="i-lucide-monitor"
          :title="t('auth.mfa.desktopRequiredTitle')"
          :description="t('settings.mfa.desktopRequiredLong')"
        />
        <div class="space-y-3 rounded-xl border border-[var(--people-border)] p-4">
          <MfaQrCode
            :uri="pendingEnrollment.otpauth_uri"
            :secret="pendingEnrollment.secret"
          />
          <MfaRecoveryCodes :codes="pendingEnrollment.recovery_codes" />
        </div>
        <UFormField
          :label="t('settings.mfa.codeFromApp')"
          name="mfa-code"
          required
        >
          <UInput
            v-model="mfaCode"
            class="w-full max-w-xs"
            inputmode="numeric"
            autocomplete="one-time-code"
            placeholder="123456"
          />
        </UFormField>
        <div class="flex gap-3">
          <UButton
            :loading="busyMfa"
            :disabled="busyMfa || busyCodes || !mfaCode.trim()"
            icon="i-lucide-check"
            @click="confirmEnrollment"
          >
            {{ t('settings.mfa.confirmEnable') }}
          </UButton>
          <UButton
            variant="ghost"
            :disabled="busyMfa"
            @click="pendingEnrollment = null"
          >
            {{ t('common.cancel') }}
          </UButton>
        </div>
      </template>

      <template v-else-if="mfaStatus && !loadingMfa">
        <UAlert
          v-if="!isDesktop"
          color="neutral"
          variant="soft"
          icon="i-lucide-monitor"
          :title="t('settings.mfa.desktopRequiredSetup')"
          :description="t('settings.mfa.desktopRequiredSetupDesc')"
        />
        <UFormField
          :label="t('settings.password.currentLabel')"
          name="mfa-password"
          required
        >
          <AuthPasswordInput
            v-model="mfaPassword"
            class="w-full max-w-md"

            icon="i-lucide-lock-keyhole"
            autocomplete="current-password"
            :placeholder="t('settings.password.confirmPlaceholder')"
          />
        </UFormField>
        <div class="flex flex-wrap gap-3">
          <UButton
            :loading="busyMfa"
            :disabled="busyMfa || busyCodes || !mfaPassword || !isDesktop"
            icon="i-lucide-shield-plus"
            @click="startEnrollment"
          >
            {{ mfaStatus?.enabled ? t('settings.mfa.replaceAuth') : t('settings.mfa.enableMfa') }}
          </UButton>
          <UButton
            v-if="mfaStatus?.enabled"
            variant="soft"
            :loading="busyCodes"
            :disabled="busyCodes || busyMfa || !mfaPassword"
            icon="i-lucide-key-round"
            @click="regenerateRecoveryCodes"
          >
            {{ t('settings.mfa.issueCodes') }}
          </UButton>
          <UButton
            v-if="mfaStatus?.enabled"
            color="error"
            variant="soft"
            :loading="busyMfa"
            :disabled="busyMfa || busyCodes || !mfaPassword"
            icon="i-lucide-shield-off"
            @click="disableMfa"
          >
            {{ t('settings.mfa.turnOff') }}
          </UButton>
        </div>

        <div
          v-if="regeneratedCodes.length"
          class="rounded-xl border border-[var(--people-border)] p-4"
        >
          <MfaRecoveryCodes
            :codes="regeneratedCodes"
            :title="t('settings.mfa.newCodesTitle')"
            :description="t('settings.mfa.newCodesDesc')"
            dismissable
            @dismiss="regeneratedCodes = []"
          />
        </div>
      </template>
    </section>

    <section class="people-card space-y-4 p-5 sm:p-6">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 class="font-semibold">
            {{ t('settings.sessions.title') }}
          </h3>
          <p class="mt-1 text-sm text-muted">
            {{ t('settings.sessions.description') }}
          </p>
        </div>
        <UButton
          v-if="sessions.length > 1"
          color="error"
          variant="soft"
          size="sm"
          icon="i-lucide-log-out"
          :loading="revokingSession === 'all'"
          :disabled="revokingSession !== null || loadingSessions"
          @click="revokeAllSessions"
        >
          {{ t('settings.sessions.signOutEverywhere') }}
        </UButton>
      </div>
      <p
        v-if="loadingSessions"
        role="status"
        class="text-sm text-muted"
      >
        {{ t('settings.sessions.loading') }}
      </p>
      <UAlert
        v-if="sessionsError"
        color="error"
        :title="t('settings.sessions.loadError')"
        :description="sessionsError"
        :actions="[{ label: t('common.retry'), onClick: loadSessions }]"
      />
      <ul class="divide-y divide-[var(--people-border)]">
        <li
          v-for="device in sessions"
          :key="device.id"
          class="flex flex-wrap items-center justify-between gap-3 py-3"
        >
          <div class="min-w-0">
            <p class="break-words text-sm font-medium">
              {{ deviceLabel(device) }}
              <UBadge
                v-if="device.is_current"
                size="sm"
                variant="soft"
                class="ml-2"
              >
                {{ t('settings.sessions.thisDevice') }}
              </UBadge>
            </p>
            <p class="mt-1 text-xs text-muted">
              {{ t('settings.sessions.lastUsed', { time: shortTime(device.last_used_at || device.created_at), ip: device.ip_address || t('settings.sessions.unknownAddress') }) }}
            </p>
          </div>
          <UButton
            v-if="!device.is_current"
            size="sm"
            variant="ghost"
            color="error"
            :loading="revokingSession === device.id"
            :disabled="revokingSession !== null || loadingSessions"
            @click="revokeSession(device.id)"
          >
            {{ t('settings.sessions.revoke') }}
          </UButton>
        </li>
        <li
          v-if="!loadingSessions && !sessionsError && !sessions.length"
          class="py-3 text-sm text-muted"
        >
          {{ t('settings.sessions.noSessions') }}
        </li>
      </ul>
    </section>
  </div>
</template>
