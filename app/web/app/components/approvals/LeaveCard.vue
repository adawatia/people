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
  <RecordCard>
    <template #identity>
      <div class="record-card-person">
        <EmployeeAvatar
          :src="props.item.employee_photo_url"
          :name="props.item.employee_name || `Employee #${props.item.employee_id}`"
          size="md"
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
      </div>
      <div class="record-card-status">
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
              size="sm"
              :aria-label="t('workflow.actions.moreOptions')"
              :disabled="props.busy"
            />
          </UTooltip>
        </UDropdownMenu>
      </div>
    </template>
    <template #default>
      <dl class="record-card-facts">
        <div>
          <dt class="record-card-label">
            Leave type
          </dt>
          <dd class="record-card-value">
            {{ props.item.leave_type_name || `Leave #${props.item.leave_type_id}` }}
          </dd>
        </div>
        <div>
          <dt class="record-card-label">
            Dates
          </dt>
          <dd class="record-card-value">
            {{ props.dateRangeText }}
          </dd>
        </div>
        <div>
          <dt class="record-card-label">
            Duration
          </dt>
          <dd class="record-card-value">
            {{ props.item.days_count }} day{{ props.item.days_count === 1 ? '' : 's' }}
          </dd>
        </div>
      </dl>
      <div class="record-card-note">
        <p class="record-card-label">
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
    </template>
    <template #actions>
      <div class="record-card-action-group">
        <UTooltip
          v-if="props.canReject"
          :text="!props.canAct ? t('workflow.waitingOtherStep', { step: props.item.approval_summary?.current_step_label || '' }) : ''"
        >
          <UButton
            color="neutral"
            variant="soft"
            icon="i-lucide-x"
            :disabled="!props.canAct || props.busy"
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
    </template>
  </RecordCard>
</template>
