<script setup lang="ts">
import type { ApprovalInstanceSummary } from '#shared/types/approval-flow'

const props = defineProps<{
  summary?: ApprovalInstanceSummary | null
}>()

const { t, locale } = useI18n()

const intlLocale = computed(() => locale.value === 'hi' ? 'hi-IN' : 'en-IN')

function formatTimestamp(value?: string | null) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat(intlLocale.value, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit'
  }).format(date)
}

const pillLabel = computed(() => {
  const s = props.summary
  if (!s) return ''
  if (s.status === 'PENDING' && s.current_step_order) {
    return t('workflow.stepProgress', { current: s.current_step_order, total: s.total_steps })
  }
  return s.flow_name
})

function stepIcon(status: string) {
  switch (status) {
    case 'APPROVED': return 'i-lucide-circle-check'
    case 'PENDING': return 'i-lucide-clock-3'
    case 'REJECTED': return 'i-lucide-circle-x'
    case 'SKIPPED': return 'i-lucide-skip-forward'
    default: return 'i-lucide-circle-dashed'
  }
}

function stepTone(status: string) {
  switch (status) {
    case 'APPROVED': return 'text-emerald-600 dark:text-emerald-400'
    case 'PENDING': return 'text-amber-600 dark:text-amber-400'
    case 'REJECTED': return 'text-rose-600 dark:text-rose-400'
    default: return 'text-muted'
  }
}
</script>

<template>
  <UPopover
    v-if="summary"
    :content="{ align: 'start', side: 'bottom' }"
  >
    <UTooltip :text="t('workflow.viewTrailTooltip')">
      <UButton
        size="xs"
        color="info"
        variant="soft"
        icon="i-lucide-git-branch"
        class="shrink-0 font-medium"
      >
        {{ pillLabel }}
      </UButton>
    </UTooltip>
    <template #content>
      <div class="w-80 space-y-3 p-4">
        <div class="flex items-start justify-between gap-2 border-b border-[var(--people-border)] pb-2.5">
          <div class="min-w-0">
            <p class="truncate text-xs font-semibold">
              {{ summary.flow_name }}
            </p>
            <p class="text-[11px] text-muted">
              {{ summary.current_step_label ? `${t('workflow.currentStep')}: ${summary.current_step_label}` : t('workflow.trailTitle') }}
            </p>
          </div>
          <StatusBadge
            :status="summary.status"
            size="xs"
          />
        </div>
        <ol class="space-y-2.5">
          <li
            v-for="step in summary.steps"
            :key="step.id"
            class="flex items-start gap-2.5 text-xs"
          >
            <UIcon
              :name="stepIcon(step.status)"
              class="mt-0.5 size-4 shrink-0"
              :class="stepTone(step.status)"
            />
            <div class="min-w-0 flex-1">
              <div class="flex items-center justify-between gap-2">
                <span class="font-semibold">
                  {{ step.step_order }}. {{ step.label || t(`workflow.approverTypes.${step.approver_type}`) }}
                </span>
                <StatusBadge
                  :status="step.status"
                  size="xs"
                />
              </div>
              <p
                v-if="step.acted_by_name || step.resolved_approver_name"
                class="mt-0.5 text-[11px] text-muted"
              >
                {{ step.acted_by_name ? `${step.acted_by_name} · ${formatTimestamp(step.acted_at)}` : step.resolved_approver_name }}
              </p>
              <p
                v-if="step.remarks"
                class="mt-0.5 text-[11px] italic text-muted"
              >
                {{ step.remarks }}
              </p>
            </div>
          </li>
        </ol>
      </div>
    </template>
  </UPopover>
</template>
