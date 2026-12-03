<script setup lang="ts">
import type { SessionSummary } from '#shared/types/auth'

defineProps<{
  sessions: SessionSummary[]
  loading: boolean
  error: string
  revokingSession: number | 'all' | null
}>()

const emit = defineEmits<{
  reload: []
  revoke: [id: number]
  revokeAll: []
}>()

const deviceLabel = (session: SessionSummary) => formatDeviceLabel(session.user_agent)
const shortTime = (value: string | null | undefined) => value ? new Date(value).toLocaleString() : '—'
</script>

<template>
  <section class="people-card workforce-panel space-y-4 p-5 sm:p-6">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h3 class="font-semibold">
          Signed-in devices
        </h3>
        <p class="mt-1 text-sm text-muted">
          Sessions currently able to act as you. Revoke anything you do not recognise.
        </p>
      </div>
      <UButton
        v-if="sessions.length > 1"
        color="error"
        variant="soft"
        size="sm"
        icon="i-lucide-log-out"
        :loading="revokingSession === 'all'"
        :disabled="revokingSession !== null || loading"
        @click="emit('revokeAll')"
      >
        Sign out everywhere
      </UButton>
    </div>
    <div
      v-if="loading"
      class="space-y-3"
      role="status"
    >
      <span class="sr-only">Loading signed-in devices…</span>
      <USkeleton
        v-for="i in 3"
        :key="i"
        class="h-14 w-full rounded-xl"
      />
    </div>
    <UAlert
      v-if="error"
      color="error"
      title="Devices could not be loaded"
      :description="error"
      :actions="[{ label: 'Retry', onClick: () => emit('reload') }]"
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
              This device
            </UBadge>
          </p>
          <p class="mt-1 text-xs text-muted">
            Last used {{ shortTime(device.last_used_at || device.created_at) }} · {{ device.ip_address || 'unknown address' }}
          </p>
        </div>
        <UButton
          v-if="!device.is_current"
          size="sm"
          variant="ghost"
          color="error"
          :loading="revokingSession === device.id"
          :disabled="revokingSession !== null || loading"
          @click="emit('revoke', device.id)"
        >
          Revoke
        </UButton>
      </li>
      <li
        v-if="!loading && !error && !sessions.length"
        class="py-3 text-sm text-muted"
      >
        No active sessions found.
      </li>
    </ul>
  </section>
</template>
