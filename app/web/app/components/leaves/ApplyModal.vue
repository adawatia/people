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
    title="Request leave"
    description="The final day count is calculated by the leave policy."
  >
    <template #body>
      <div class="mt-6 grid gap-5 sm:grid-cols-2">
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
        <UFormField
          label="From"
          required
        >
          <UInput
            v-model="form.from_date"
            class="w-full"
            type="date"
            size="xl"
            :min="localDateKey()"
          />
        </UFormField>
        <UFormField
          label="To"
          :error="props.estimatedDays <= 0 ? 'Enter a valid date range with end on or after start.' : undefined"
          required
        >
          <UInput
            v-model="form.to_date"
            class="w-full"
            type="date"
            size="xl"
            :min="form.from_date"
            :disabled="form.half_day"
          />
        </UFormField>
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
            placeholder="Give your approver enough context."
          />
        </UFormField>
      </div>
      <div class="mt-5 grid gap-3 rounded-2xl bg-[var(--people-forest)] p-4 text-sm sm:grid-cols-3">
        <div>
          <p class="text-xs font-medium text-muted">
            Estimated request
          </p>
          <p class="mt-1 font-semibold">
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
      <div class="sticky bottom-0 -mx-5 mt-6 flex flex-col-reverse gap-3 border-t border-[var(--people-border)] bg-[var(--people-surface)] px-5 pt-4 sm:static sm:mx-0 sm:flex-row sm:justify-end sm:border-0 sm:p-0">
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
