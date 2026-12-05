<script setup lang="ts">
import type { LeaveBalance } from '#shared/types/leave'

const open = defineModel<boolean>('open', { default: false })
const form = defineModel<{
  leave_type_id: number
  from_date: string
  to_date: string
  half_day: boolean
  reason: string
}>('form', { required: true })

const props = defineProps<{
  estimatedDays: number
  selectedBalance?: LeaveBalance
  formValid: boolean
  submitting: boolean
}>()

const emit = defineEmits<{
  submit: []
}>()
</script>

<template>
  <UModal
    v-model:open="open"
    class="people-form-modal"
    title="Request leave"
    description="The final day count is calculated by the leave policy."
  >
    <template #body>
      <div class="leave-request-fields grid gap-5 sm:grid-cols-2">
        <UFormField
          class="sm:col-span-2"
          label="Leave type"
          required
        >
          <RemoteSelect
            v-model="form.leave_type_id"
            endpoint="leaves/types"
            label="Select leave type"
            :filters="{ is_active: true }"
          />
        </UFormField>
        <ListDateEntry
          v-model="form.from_date"
          label="Start date"
          :min="localDateKey()"
          required
        />
        <ListDateEntry
          v-model="form.to_date"
          label="End date"
          :min="form.from_date || localDateKey()"
          :disabled="form.half_day"
          required
        />
        <label class="sm:col-span-2 flex cursor-pointer items-start gap-3 rounded-xl border border-[var(--people-border)] p-4">
          <UCheckbox v-model="form.half_day" />
          <span>
            <span class="block text-sm font-semibold">Half-day leave</span>
            <span class="mt-1 block text-xs text-muted">The start date will be used as the half-day date.</span>
          </span>
        </label>
        <UFormField
          class="sm:col-span-2"
          label="Reason"
          :error="form.reason && form.reason.trim().length < 3 ? 'Enter at least 3 characters.' : undefined"
          required
        >
          <UTextarea
            v-model="form.reason"
            class="w-full"
            :rows="4"
            placeholder="Reason for leave"
          />
        </UFormField>
      </div>
      <div class="leave-balance-summary mt-5 grid gap-3 rounded-2xl bg-[var(--people-forest)] p-4 text-sm sm:grid-cols-3">
        <div class="leave-balance-estimate">
          <p class="text-xs font-medium text-muted">
            Estimated request
          </p>
          <p class="mt-1 text-lg font-semibold tabular-nums">
            {{ props.estimatedDays }} day{{ props.estimatedDays === 1 ? '' : 's' }}
          </p>
        </div>
        <div>
          <p class="text-xs font-medium text-muted">
            Available now
          </p>
          <p class="mt-1 font-semibold">
            {{ props.selectedBalance?.available ?? 0 }} days
          </p>
        </div>
        <div>
          <p class="text-xs font-medium text-muted">
            After approval
          </p>
          <p class="mt-1 font-semibold">
            {{ Math.max(0, (props.selectedBalance?.available || 0) - props.estimatedDays) }} days
          </p>
        </div>
      </div>
      <UAlert
        v-if="props.estimatedDays > (props.selectedBalance?.available || 0)"
        class="mt-4"
        color="warning"
        variant="soft"
        icon="i-lucide-triangle-alert"
        description="This estimate exceeds your currently available balance. The server will validate the exact policy-adjusted duration."
      />
    </template>
    <template #footer>
      <div class="form-actions">
        <UButton
          color="neutral"
          variant="soft"
          @click="open = false"
        >
          Cancel
        </UButton>
        <UButton
          icon="i-lucide-send"
          :loading="props.submitting"
          :disabled="props.submitting || !props.formValid"
          @click="emit('submit')"
        >
          Submit request
        </UButton>
      </div>
    </template>
  </UModal>
</template>
