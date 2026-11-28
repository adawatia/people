<script setup lang="ts">
import type { FormError, FormErrorEvent } from '@nuxt/ui'
import type { MfaChallenge } from '#shared/types/auth'

definePageMeta({ layout: 'auth' })
const { t } = useI18n()
useSeoMeta({ title: () => `${t('auth.techSignInTitle')} · HR365°` })

/**
 * Super Admin sign-in. Deliberately a different route from /login: the technical
 * identity is not a business role, it is a break-glass account with a stricter
 * session policy and (once enrolled) a mandatory second factor. Business users
 * never see this page, and a business account cannot authenticate here.
 */
const route = useRoute()
const auth = useAuth()
const form = reactive({ identity: '', password: '' })
const formRef = useTemplateRef('formRef')
const errorMessage = ref('')
const errorTitle = ref('')
const rateLimited = ref(false)
const challenge = ref<MfaChallenge | null>(null)
const countdown = ref(0)
let countdownTimer: ReturnType<typeof setInterval> | null = null

/** Set when /settings sends the user back here after a password change. */
const notice = computed(() => (typeof route.query.notice === 'string' ? route.query.notice : ''))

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
      if (rateLimited.value) {
        errorMessage.value = ''
        errorTitle.value = ''
        rateLimited.value = false
      }
    }
  }, 1000)
}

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
    errors.push({ name: 'identity', message: t('auth.techUsernameRequired') })
  } else if (id.includes('@') || id.startsWith('+') || /^\d+$/.test(id)) {
    errors.push({
      name: 'identity',
      message: t('auth.techUsernameNoEmailOrPhone')
    })
  }
  if (!state.password) {
    errors.push({ name: 'password', message: t('auth.passwordRequired') })
  }
  return errors
}

function onError(event: FormErrorEvent) {
  if (!form.identity.trim() || !form.password) {
    errorMessage.value = t('auth.enterTechCredentials')
  } else if (event.errors?.[0]?.message) {
    errorMessage.value = event.errors[0].message
  }
}

watch(() => form.identity, () => {
  if (errorMessage.value && countdown.value === 0) {
    errorMessage.value = ''
    errorTitle.value = ''
    rateLimited.value = false
  }
  formRef.value?.clear()
})
watch(() => form.password, () => {
  if (errorMessage.value && countdown.value === 0) {
    errorMessage.value = ''
    errorTitle.value = ''
    rateLimited.value = false
  }
  formRef.value?.clear()
})

async function submit() {
  if (auth.loading.value || countdown.value > 0) return
  errorMessage.value = ''
  errorTitle.value = ''
  rateLimited.value = false

  try {
    const result = await auth.login({ ...form, accountType: 'super_admin' })
    if ('mfa_required' in result) {
      challenge.value = result
      return
    }
    await navigateTo(result.must_change_password ? '/settings?change-password=1' : destination())
  } catch (error) {
    const candidate = error as { data?: { statusMessage?: string, message?: string, detail?: string }, statusMessage?: string, statusCode?: number }
    const status = candidate.statusCode || 401
    const rawMsg = candidate.data?.detail || candidate.data?.statusMessage || candidate.data?.message || candidate.statusMessage || ''

    if (status === 429) {
      rateLimited.value = true
      errorTitle.value = t('auth.tooManyAttemptsTitle')
      errorMessage.value = rawMsg || t('auth.tooManyAttemptsBody')
      startCountdown(30)
    } else {
      errorTitle.value = t('auth.invalidCredentialsTitle')
      errorMessage.value = rawMsg === 'Invalid login credentials'
        ? t('auth.checkTechCredentials')
        : (rawMsg || t('auth.credentialsNotAccepted'))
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
      account-type="super_admin"
      @verified="afterMfa"
      @cancelled="challenge = null"
    />
    <template v-else>
      <h1>{{ t('auth.techSignInHeading') }}</h1>
      <p class="auth-description">
        {{ t('auth.techSignInSubtitle') }}
      </p>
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
          :label="t('auth.techUsernameLabel')"
          name="identity"
          required
        >
          <UInput
            v-model="form.identity"
            class="w-full"
            size="xl"
            autocomplete="username"
            :placeholder="t('auth.techUsernamePlaceholder')"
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
      <p class="auth-security-note">
        {{ t('auth.techSecurityNote') }}
      </p>
      <div class="auth-secondary-links">
        <NuxtLink
          to="/login"
          class="auth-link"
        ><UIcon
          name="i-lucide-arrow-left"
          class="mr-2 size-4"
        />{{ t('auth.employeeSignInLink') }}</NuxtLink>
      </div>
    </template>
  </div>
</template>
