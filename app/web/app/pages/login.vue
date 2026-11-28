<script setup lang="ts">
import type { FormError, FormErrorEvent } from '@nuxt/ui'
import type { MfaChallenge } from '#shared/types/auth'

definePageMeta({ layout: 'auth' })
const { t } = useI18n()
useSeoMeta({ title: () => `${t('auth.signInTitle')} · HR365°` })
const route = useRoute()
const auth = useAuth()
const form = reactive({ identity: '', password: '' })
const formRef = useTemplateRef('formRef')
const errorMessage = ref('')
const errorTitle = ref('')
const errorKind = ref<'rate' | 'technical' | 'credentials' | ''>('')
const challenge = ref<MfaChallenge | null>(null)
const rememberMe = ref(false)
const countdown = ref(0)
let countdownTimer: ReturnType<typeof setInterval> | null = null

/** Set when /settings sends the user back here after a password change. */
const notice = computed(() => (typeof route.query.notice === 'string' ? route.query.notice : ''))

/**
 * Every workforce role — employee, manager, unit HR, organization HR,
 * organization owner — signs in here. Permissions and scope are resolved after
 * authentication, so the login form never asks what someone is.
 */
function destination() {
  return safeInternalPath(route.query.redirect)
}

function startCountdown(seconds: number) {
  if (countdownTimer) clearInterval(countdownTimer)
  countdown.value = seconds
  countdownTimer = setInterval(() => {
    if (countdown.value > 1) {
      countdown.value -= 1
    } else {
      countdown.value = 0
      if (countdownTimer) {
        clearInterval(countdownTimer)
        countdownTimer = null
      }
      if (errorKind.value === 'rate') {
        errorMessage.value = ''
        errorTitle.value = ''
        errorKind.value = ''
      }
    }
  }, 1000)
}

onMounted(() => {
  if (import.meta.client) {
    try {
      const saved = localStorage.getItem('hr365_remembered_identity') || localStorage.getItem('emploi_remembered_identity')
      if (saved) {
        form.identity = saved
        rememberMe.value = true
      }
    } catch {
      // Storage access may be restricted in private browsing
    }
  }
})

onUnmounted(() => {
  if (countdownTimer) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
})

function validate(state: { identity?: string, password?: string }): FormError[] {
  const errors: FormError[] = []
  const id = state.identity?.trim() || ''
  if (!id) {
    errors.push({ name: 'identity', message: t('auth.identityRequired') })
  } else if (id.includes('@')) {
    errors.push({ name: 'identity', message: t('auth.noEmailIdentity') })
  }
  if (!state.password) {
    errors.push({ name: 'password', message: t('auth.passwordRequired') })
  }
  return errors
}

function onError(event: FormErrorEvent) {
  if (!form.identity.trim() || !form.password) {
    errorMessage.value = t('auth.enterIdentityAndPassword')
  } else if (event.errors?.[0]?.message) {
    errorMessage.value = event.errors[0].message
  }
}

watch(() => form.identity, () => {
  if (errorMessage.value && countdown.value === 0) {
    errorMessage.value = ''
    errorTitle.value = ''
    errorKind.value = ''
  }
  formRef.value?.clear()
})
watch(() => form.password, () => {
  if (errorMessage.value && countdown.value === 0) {
    errorMessage.value = ''
    errorTitle.value = ''
    errorKind.value = ''
  }
  formRef.value?.clear()
})

async function submit() {
  if (auth.loading.value || countdown.value > 0) return
  errorMessage.value = ''
  errorTitle.value = ''
  errorKind.value = ''

  try {
    const result = await auth.login({ ...form, accountType: 'employee' })

    if (import.meta.client) {
      try {
        if (rememberMe.value && form.identity.trim()) {
          localStorage.setItem('hr365_remembered_identity', form.identity.trim())
          localStorage.removeItem('emploi_remembered_identity')
        } else {
          localStorage.removeItem('hr365_remembered_identity')
          localStorage.removeItem('emploi_remembered_identity')
        }
      } catch {
        // Storage access may be restricted
      }
    }

    if ('mfa_required' in result) {
      challenge.value = result
      return
    }
    // A temporary password (set by HR or ERP) must be replaced before the
    // person can use the account normally.
    await navigateTo(result.must_change_password ? '/settings?change-password=1' : destination())
  } catch (error) {
    const candidate = error as { data?: { statusMessage?: string, message?: string, detail?: string }, statusMessage?: string, statusCode?: number }
    const status = candidate.statusCode || 401
    const rawMsg = candidate.data?.detail || candidate.data?.statusMessage || candidate.data?.message || candidate.statusMessage || ''

    if (status === 429) {
      errorKind.value = 'rate'
      errorTitle.value = t('auth.tooManyAttemptsTitle')
      errorMessage.value = rawMsg || t('auth.tooManyAttemptsBody')
      startCountdown(30)
    } else if (status === 403 && typeof rawMsg === 'string' && rawMsg.toLowerCase().includes('technical')) {
      errorKind.value = 'technical'
      errorTitle.value = t('auth.technicalAccountTitle')
      errorMessage.value = rawMsg || t('auth.technicalAccountBody')
    } else {
      errorKind.value = 'credentials'
      errorTitle.value = t('auth.invalidCredentialsTitle')
      errorMessage.value = rawMsg || t('auth.invalidCredentialsBody')
    }
  }
}

async function afterMfa() {
  await navigateTo(auth.mustChangePassword.value ? '/settings?change-password=1' : destination())
}
</script>

<template>
  <div>
    <AuthMfaChallenge
      v-if="challenge"
      :mfa-token="challenge.mfa_token"
      :enrollment-required="challenge.enrollment_required"
      account-type="employee"
      @verified="afterMfa"
      @cancelled="challenge = null"
    />
    <template v-else>
      <h1>{{ t('auth.signInHeading') }}</h1>
      <UForm
        ref="formRef"
        :state="form"
        :validate="validate"
        class="auth-form"
        :aria-busy="auth.loading.value"
        @submit="submit"
        @error="onError"
      >
        <UFormField
          :label="t('auth.identityLabel')"
          name="identity"
          required
        >
          <UInput
            v-model="form.identity"
            class="w-full"
            size="xl"
            autocomplete="username"
            :placeholder="t('auth.identityPlaceholder')"
            :autocapitalize="'none'"
            :spellcheck="false"
          />
        </UFormField>
        <UFormField
          :label="t('auth.passwordLabel')"
          name="password"
          required
        >
          <AuthPasswordInput v-model="form.password" />
        </UFormField>

        <div class="flex items-center justify-between min-h-[44px]">
          <UCheckbox
            v-model="rememberMe"
            :label="t('auth.rememberMe')"
            name="remember"
            size="md"
            :ui="{
              root: 'items-center cursor-pointer select-none',
              base: 'cursor-pointer size-4 shrink-0',
              label: 'cursor-pointer text-sm font-normal text-muted hover:text-default transition-colors'
            }"
          />
          <NuxtLink
            to="/forgot-password"
            class="auth-link text-sm"
          >{{ t('auth.forgotPasswordLink') }}</NuxtLink>
        </div>

        <div
          v-if="notice === 'password-changed'"
          role="status"
        >
          <UAlert
            color="success"
            variant="soft"
            icon="i-lucide-shield-check"
            :description="t('auth.passwordChangedNotice')"
          />
        </div>

        <div
          v-if="errorMessage"
          role="alert"
        >
          <UAlert
            color="error"
            variant="soft"
            icon="i-lucide-circle-alert"
            :title="errorTitle || undefined"
            :description="countdown > 0 ? t('auth.tooManyCountdown', { seconds: countdown }) : errorMessage"
            :actions="errorKind === 'technical' ? [{ label: t('auth.goToTechnicalSignIn'), to: '/admin/login' }] : undefined"
          />
        </div>

        <UButton
          type="submit"
          block
          size="xl"
          :loading="auth.loading.value"
          :disabled="auth.loading.value || countdown > 0"
          trailing-icon="i-lucide-arrow-right"
        >
          {{ countdown > 0 ? t('auth.tryAgainIn', { seconds: countdown }) : t('auth.signInButton') }}
        </UButton>
      </UForm>
      <div class="auth-secondary-links">
        <NuxtLink
          to="/admin/login"
          class="auth-link"
        >{{ t('auth.technicalSignInLink') }} <UIcon
          name="i-lucide-arrow-up-right"
          class="ml-1 size-4"
        /></NuxtLink>
      </div>
    </template>
  </div>
</template>
