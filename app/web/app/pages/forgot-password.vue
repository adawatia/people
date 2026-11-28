<script setup lang="ts">
definePageMeta({ layout: 'auth' })
const { t } = useI18n()
useSeoMeta({ title: () => `${t('auth.recoverTitle')} · HR365°` })

const identity = ref('')
const code = ref('')
const password = ref('')
const confirmation = ref('')
const recoveryToken = ref('')
const resetToken = ref('')
const step = ref<'identify' | 'verify' | 'reset' | 'done'>('identify')
const errorMessage = ref('')
const loading = ref(false)

const message = (error: unknown) => (error as { data?: { statusMessage?: string, detail?: string }, statusMessage?: string, message?: string }).data?.statusMessage
  || (error as { data?: { detail?: string } }).data?.detail
  || (error as { statusMessage?: string }).statusMessage
  || (error as { message?: string }).message
  || t('auth.recoveryFailed')

function handleRecoveryError(error: unknown) {
  const detail = message(error)
  if (detail.toLowerCase().includes('recovery session')) {
    recoveryToken.value = ''
    resetToken.value = ''
    code.value = ''
    password.value = ''
    confirmation.value = ''
    step.value = 'identify'
    errorMessage.value = t('auth.recoveryExpired')
    return
  }
  errorMessage.value = detail
}

async function start() {
  if (loading.value) return
  errorMessage.value = ''
  if (!identity.value.trim()) {
    errorMessage.value = t('auth.enterIdentityPrompt')
    return
  }
  if (identity.value.includes('@')) {
    errorMessage.value = t('auth.noEmailIdentity')
    return
  }
  loading.value = true
  try {
    const result = await $fetch<{ recovery_token: string }>('/api/session/password-recovery/start', { method: 'POST', body: { identity: identity.value.trim() } })
    recoveryToken.value = result.recovery_token
    step.value = 'verify'
  } catch (error) {
    errorMessage.value = message(error)
  } finally {
    loading.value = false
  }
}

async function verify() {
  if (loading.value) return
  errorMessage.value = ''
  if (!code.value.trim()) {
    errorMessage.value = t('auth.enterAuthCode')
    return
  }
  loading.value = true
  try {
    const result = await $fetch<{ recovery_token: string }>('/api/session/password-recovery/verify', { method: 'POST', body: { recovery_token: recoveryToken.value, code: code.value.trim() } })
    resetToken.value = result.recovery_token
    step.value = 'reset'
  } catch (error) {
    handleRecoveryError(error)
  } finally {
    loading.value = false
  }
}

async function reset() {
  if (loading.value) return
  errorMessage.value = ''
  if (password.value !== confirmation.value) {
    errorMessage.value = t('auth.passwordsMismatch')
    return
  }
  loading.value = true
  try {
    await $fetch('/api/session/password-recovery/reset', { method: 'POST', body: { reset_token: resetToken.value, new_password: password.value } })
    step.value = 'done'
  } catch (error) {
    handleRecoveryError(error)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <h1>{{ step === 'done' ? t('auth.recoverDoneHeading') : t('auth.recoverHeading') }}</h1>
    <p class="auth-description">
      {{ t('auth.recoverSubtitle') }}
    </p>
    <ol
      class="auth-steps"
      :aria-label="t('auth.recoveryStepsAria')"
    >
      <li :aria-current="step === 'identify' ? 'step' : undefined">
        1. {{ t('auth.steps.account') }}
      </li>
      <li :aria-current="step === 'verify' ? 'step' : undefined">
        2. {{ t('auth.steps.verify') }}
      </li>
      <li :aria-current="step === 'reset' ? 'step' : undefined">
        3. {{ t('auth.steps.password') }}
      </li>
      <li :aria-current="step === 'done' ? 'step' : undefined">
        4. {{ t('auth.steps.complete') }}
      </li>
    </ol>
    <div
      v-if="errorMessage"
      role="alert"
    >
      <UAlert
        color="error"
        variant="soft"
        :description="errorMessage"
      />
    </div>
    <form
      v-if="step !== 'done'"
      class="auth-form"
      :aria-busy="loading"
      @submit.prevent="step === 'identify' ? start() : step === 'verify' ? verify() : reset()"
    >
      <UFormField
        v-if="step === 'identify'"
        :label="t('auth.identityLabel')"
        name="identity"
        required
      >
        <UInput
          v-model="identity"
          class="w-full"
          size="xl"
          autocomplete="username"
          :placeholder="t('auth.identityPlaceholder')"
          :autocapitalize="'none'"
          :spellcheck="false"
        />
      </UFormField>
      <UFormField
        v-else-if="step === 'verify'"
        :label="t('auth.authenticatorCodeLabel')"
        name="code"
        required
      >
        <UInput
          v-model="code"
          class="w-full"
          size="xl"
          inputmode="numeric"
          autocomplete="one-time-code"
          :placeholder="t('auth.authenticatorCodePlaceholder')"
          autofocus
        />
      </UFormField>
      <template v-else>
        <UFormField
          :label="t('auth.newPasswordLabel')"
          name="password"
          required
        >
          <AuthPasswordInput
            v-model="password"
            autocomplete="new-password"
            :placeholder="t('auth.newPasswordPlaceholder')"
          />
        </UFormField>
        <UFormField
          :label="t('auth.confirmPasswordLabel')"
          name="confirmation"
          required
        >
          <AuthPasswordInput
            v-model="confirmation"
            autocomplete="new-password"
            :placeholder="t('auth.confirmPasswordPlaceholder')"
          />
        </UFormField>
      </template>
      <UButton
        type="submit"
        block
        size="xl"
        :loading="loading"
        :disabled="loading"
        trailing-icon="i-lucide-arrow-right"
      >
        {{ step === 'identify' ? t('auth.continueBtn') : step === 'verify' ? t('auth.verifyAuthBtn') : t('auth.setNewPasswordBtn') }}
      </UButton>
    </form>
    <div
      v-else
      class="mt-6"
      role="status"
    >
      <UAlert
        color="success"
        variant="soft"
        :title="t('auth.passwordChangedTitle')"
        :description="t('auth.passwordChangedBody')"
      />
    </div>
    <div class="auth-secondary-links">
      <NuxtLink
        to="/login"
        class="auth-link"
      ><UIcon
        name="i-lucide-arrow-left"
        class="mr-2 size-4"
      />{{ step === 'done' ? t('auth.returnToSignIn') : t('auth.backToSignIn') }}</NuxtLink>
    </div>
  </div>
</template>
