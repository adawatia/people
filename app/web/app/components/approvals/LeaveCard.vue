<script setup lang="ts">
import type { LeaveApplication } from '#shared/types/leave'

const props = defineProps<{
  item: LeaveApplication
  canAct: boolean
  canReject: boolean
  busy: boolean
  menuItems: { label: string, icon: string, disabled?: boolean, onSelect: () => void }[][]
  dateRangeText: string
  cancellationDateText: string
}>()

const emit = defineEmits<{
  approve: [item: LeaveApplication]
  reject: [item: LeaveApplication]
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
        <h3 class="break-words font-semibold">
          {{ props.item.employee_name || `Employee #${props.item.employee_id}` }}
        </h3>
        <p class="mt-1 text-sm text-muted">
          {{ props.item.employee_code || `Employee ID ${props.item.employee_id}` }}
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
      <div class="grid gap-3 rounded-2xl bg-[var(--people-forest)] p-4 sm:grid-cols-3">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide text-muted">
            Leave type
          </p>
          <p class="mt-2 text-sm font-semibold">
            {{ props.item.leave_type_name || `Leave #${props.item.leave_type_id}` }}
          </p>
        </div>
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide text-muted">
            Dates
          </p>
          <p class="mt-2 text-sm font-semibold">
            {{ props.dateRangeText }}
          </p>
        </div>
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide text-muted">
            Duration
          </p>
          <p class="mt-2 text-sm font-semibold">
            {{ props.item.days_count }} day{{ props.item.days_count === 1 ? '' : 's' }}
          </p>
        </div>
      </div>
      <div class="mt-4">
        <p class="text-xs font-semibold uppercase tracking-wide text-muted">
          {{ props.item.status === 'CANCELLATION_PENDING' ? 'Early-return reason' : 'Employee’s reason' }}
        </p>
        <p class="mt-2 text-sm leading-6">
          {{ props.item.status === 'CANCELLATION_PENDING' ? props.item.cancellation_reason : (props.item.reason || 'No reason provided.') }}
        </p>
        <p
          v-if="props.item.status === 'CANCELLATION_PENDING'"
          class="mt-2 text-sm text-muted"
        >
          Requested early return from {{ props.cancellationDateText }}. Leave already taken remains recorded.
        </p>
      </div>
      <div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <UTooltip
          v-if="props.canReject"
          :text="!props.canAct ? t('workflow.waitingOtherStep', { step: props.item.approval_summary?.current_step_label || '' }) : ''"
        >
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
            :disabled="!props.canAct || props.busy"
            @click="emit('approve', props.item)"
          >
            {{ props.item.status === 'CANCELLATION_PENDING' ? 'Approve early return' : 'Approve leave' }}
          </UButton>
        </UTooltip>
      </div>
    </div>
  </article>
</template>
