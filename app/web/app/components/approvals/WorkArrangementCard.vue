<script setup lang="ts">
import type { WorkArrangement } from '#shared/types/work-arrangement'

const props = defineProps<{
  item: WorkArrangement
  canAct: boolean
  busy: boolean
  menuItems: { label: string, icon: string, disabled?: boolean, onSelect: () => void }[][]
  fromDateText: string
  toDateText: string
}>()

const emit = defineEmits<{
  approve: [item: WorkArrangement]
  reject: [item: WorkArrangement]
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
          <p class="mt-1 text-sm capitalize text-muted">
            {{ props.item.arrangement_type.replaceAll('_', ' ').toLowerCase() }}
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
            Dates
          </dt>
          <dd class="record-card-value">
            {{ props.fromDateText }}<span v-if="props.item.to_date !== props.item.from_date"> – {{ props.toDateText }}</span>
          </dd>
        </div>
        <div v-if="props.item.destination_location">
          <dt class="record-card-label">
            Destination
          </dt>
          <dd class="record-card-value">
            {{ props.item.destination_location }}
          </dd>
        </div>
      </dl>
      <div class="record-card-note">
        <p class="record-card-label">
          Employee’s reason
        </p>
        <p class="mt-2 text-sm leading-6">
          {{ props.item.reason }}
        </p>
      </div>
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
            :disabled="!props.canAct || props.busy"
            @click="emit('approve', props.item)"
          >
            Approve arrangement
          </UButton>
        </UTooltip>
      </div>
    </template>
  </RecordCard>
</template>
