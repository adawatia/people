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
  <RecordCard>
    <template #identity>
      <div class="record-card-person">
        <EmployeeAvatar
          :src="props.item.employee_photo_url"
          :name="props.item.employee_name || `Employee #${props.item.employee_id}`"
          size="md"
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
            Calculated overtime
          </dt>
          <dd class="record-card-value">
            {{ props.item.calculated_minutes }} minutes
          </dd>
        </div>
        <div v-if="props.item.overtime_start || props.item.overtime_end">
          <dt class="record-card-label">
            Time window
          </dt>
          <dd class="record-card-value">
            {{ props.item.overtime_start || '—' }} – {{ props.item.overtime_end || '—' }}
          </dd>
        </div>
      </dl>
    </template>
    <template #actions>
      <div class="record-card-action-group">
        <UTooltip :text="!props.canAct ? t('workflow.waitingOtherStep', { step: props.item.approval_summary?.current_step_label || '' }) : ''">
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
            :disabled="props.busy || !props.canAct || props.item.calculated_minutes <= 0"
            @click="emit('approve', props.item)"
          >
            {{ props.item.calculated_minutes > 0 ? `Approve ${props.item.calculated_minutes} minutes` : 'No minutes to approve' }}
          </UButton>
        </UTooltip>
      </div>
    </template>
  </RecordCard>
</template>
