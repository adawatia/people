<script setup lang="ts">
const props = withDefaults(defineProps<{
  status?: string | null
  tooltip?: string
  size?: 'xs' | 'sm' | 'md' | 'lg'
}>(), {
  size: 'sm'
})

const { t, te } = useI18n()

type BadgeColor = 'primary' | 'secondary' | 'success' | 'info' | 'warning' | 'error' | 'neutral'

const STATUS_STYLES: Record<string, { color: BadgeColor, icon: string }> = {
  PENDING: { color: 'warning', icon: 'i-lucide-clock-3' },
  WAITING: { color: 'neutral', icon: 'i-lucide-hourglass' },
  CANCELLATION_PENDING: { color: 'warning', icon: 'i-lucide-undo-2' },
  PENDING_ERP_RECONCILIATION: { color: 'info', icon: 'i-lucide-refresh-cw' },
  APPROVED: { color: 'success', icon: 'i-lucide-circle-check' },
  ERP_CONFIRMED: { color: 'success', icon: 'i-lucide-badge-check' },
  ACTIVE: { color: 'success', icon: 'i-lucide-circle-check' },
  WILL_RUN: { color: 'success', icon: 'i-lucide-play' },
  FALLBACK_HR: { color: 'info', icon: 'i-lucide-shield-alert' },
  REJECTED: { color: 'error', icon: 'i-lucide-circle-x' },
  FAILED: { color: 'error', icon: 'i-lucide-triangle-alert' },
  CANCELLED: { color: 'neutral', icon: 'i-lucide-ban' },
  SKIPPED: { color: 'neutral', icon: 'i-lucide-skip-forward' },
  AUTO_SKIP: { color: 'neutral', icon: 'i-lucide-skip-forward' },
  INACTIVE: { color: 'neutral', icon: 'i-lucide-circle-off' }
}

const normalized = computed(() => (props.status || '').trim().toUpperCase())
const style = computed(() => STATUS_STYLES[normalized.value] || { color: 'neutral' as BadgeColor, icon: 'i-lucide-circle-dot' })
const label = computed(() => {
  if (!normalized.value) return '—'
  const key = `workflow.status.${normalized.value}`
  if (te(key)) return t(key)
  return normalized.value.charAt(0) + normalized.value.slice(1).toLowerCase().replaceAll('_', ' ')
})
</script>

<template>
  <UTooltip
    v-if="tooltip"
    :text="tooltip"
  >
    <UBadge
      :label="label"
      :color="style.color"
      :icon="style.icon"
      :size="size"
      variant="soft"
      class="shrink-0"
    />
  </UTooltip>
  <UBadge
    v-else
    :label="label"
    :color="style.color"
    :icon="style.icon"
    :size="size"
    variant="soft"
    class="shrink-0"
  />
</template>
