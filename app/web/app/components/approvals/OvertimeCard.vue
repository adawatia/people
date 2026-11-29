<script setup lang="ts">
import type { OvertimeRecord } from '#shared/types/overtime'

const props = defineProps<{
  item: OvertimeRecord
  canAct: boolean
  busy: boolean
  menuItems: { label: string, icon: string, disabled?: boolean, onSelect: () => void }[][]
}>()

const emit = defineEmits<{
  approve: [item: OvertimeRecord]
  reject: [item: OvertimeRecord]
}>()

const { t } = useI18n()
</script>

<template>
  <article class="people-card overflow-hidden">
    <div class="flex items-start gap-4 border-b border-[var(--people-border)] p-5 sm:p-6">
      <EmployeeAvatar
        :src="props.item.employee_photo_url"
        :name="props.item.employee_name || `Employee #${props.item.employee_id}`"
        size="lg"
      />
      <div class="min-w-0 flex-1">
        <h3 class="font-semibold">
          {{ props.item.employee_name || `Employee #${props.item.employee_id}` }}
        </h3>
        <p class="mt-1 text-sm text-muted">
          {{ props.item.employee_code }} · {{ props.item.attendance_date }}
        </p>
        <div
          v-if="props.item.approval_summary"
          class="mt-2"
        >
          <ApprovalTrail :summary="props.item.approval_summary" />
        </div>
      </div>
      <div class="flex items-center gap-1.5">
        <StatusBadge :status="props.item.status" />
        <UDropdownMenu
          :items="props.menuItems"
          :content="{ align: 'end' }"
        >
          <UTooltip :text="t('workflow.actions.moreOptions')">
            <UButton
              icon="i-lucide-ellipsis-vertical"
              color="neutral"
              variant="ghost"
              size="xs"
              :aria-label="t('workflow.actions.moreOptions')"
            />
          </UTooltip>
        </UDropdownMenu>
      </div>
    </div>
    <div class="p-5 sm:p-6">
      <div class="grid gap-3 rounded-2xl bg-muted/5 p-4 sm:grid-cols-2">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide text-muted">
            Calculated overtime
          </p>
          <p class="mt-2 text-sm font-semibold">
            {{ props.item.calculated_minutes }} minutes
          </p>
        </div>
        <div v-if="props.item.overtime_start || props.item.overtime_end">
          <p class="text-xs font-semibold uppercase tracking-wide text-muted">
            Time window
          </p>
          <p class="mt-2 text-sm font-semibold">
            {{ props.item.overtime_start || '—' }} – {{ props.item.overtime_end || '—' }}
          </p>
        </div>
      </div>
      <div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <UTooltip :text="!props.canAct ? t('workflow.waitingOtherStep', { step: props.item.approval_summary?.current_step_label || '' }) : ''">
          <UButton
            color="neutral"
            variant="soft"
            icon="i-lucide-x"
            :disabled="!props.canAct"
            @click="emit('reject', props.item)"
          >
            Reject
          </UButton>
        </UTooltip>
        <UTooltip :text="!props.canAct ? t('workflow.waitingOtherStep', { step: props.item.approval_summary?.current_step_label || '' }) : ''">
          <UButton
            icon="i-lucide-check"
            :loading="props.busy"
            :disabled="props.busy || !props.canAct || props.item.calculated_minutes <= 0"
            @click="emit('approve', props.item)"
          >
            {{ props.item.calculated_minutes > 0 ? `Approve ${props.item.calculated_minutes} minutes` : 'No minutes to approve' }}
          </UButton>
        </UTooltip>
      </div>
    </div>
  </article>
</template>
