<script setup lang="ts">
defineProps<{
  mfaEnabled: boolean
  sessionCount: number
}>()
</script>

<template>
  <section class="people-card workforce-panel overflow-hidden">
    <div class="grid divide-y divide-[var(--people-border)] sm:grid-cols-3 sm:divide-x sm:divide-y-0">
      <div class="p-5">
        <UIcon
          name="i-lucide-key-round"
          class="size-5 text-primary"
        />
        <p class="mt-3 text-sm font-semibold">
          Password
        </p>
        <p class="mt-1 text-xs leading-5 text-muted">
          8+ characters, breach screened, and checked against your personal details.
        </p>
      </div>
      <div class="p-5">
        <UIcon
          :name="mfaEnabled ? 'i-lucide-shield-check' : 'i-lucide-shield-alert'"
          class="size-5 text-primary"
        />
        <p class="mt-3 text-sm font-semibold">
          {{ mfaEnabled ? 'MFA on every login' : 'MFA not enabled' }}
        </p>
        <p class="mt-1 text-xs leading-5 text-muted">
          {{ mfaEnabled ? 'A fresh password sign-in also requires your authenticator code.' : 'Turn it on below to protect new sign-ins.' }}
        </p>
      </div>
      <div class="p-5">
        <UIcon
          name="i-lucide-monitor-smartphone"
          class="size-5 text-primary"
        />
        <p class="mt-3 text-sm font-semibold">
          {{ sessionCount }} signed-in device{{ sessionCount === 1 ? '' : 's' }}
        </p>
        <p class="mt-1 text-xs leading-5 text-muted">
          Review and revoke access you do not recognize.
        </p>
      </div>
    </div>
  </section>
</template>
