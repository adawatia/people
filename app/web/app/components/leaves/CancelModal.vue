<script setup lang="ts">
import type { LeaveApplication } from '#shared/types/leave'

const props = defineProps<{
  target: LeaveApplication | null
  cancellingId: number | null
}>()

const reason = defineModel<string>('reason', { default: '' })

const emit = defineEmits<{
  close: []
  confirm: []
}>()

const currentDate = computed(() => localDateKey())
const requiresEarlyReturnReason = computed(() =>
  Boolean(
    props.target?.status === 'APPROVED'
    && props.target.from_date <= currentDate.value
    && currentDate.value <= props.target.to_date
  )
)
</script>

<template>
  <UModal
    class="people-form-modal"
    :open="!!props.target"
    title="Cancel request"
    description="Confirm cancellation. Approved leave that has started requires an early-return decision from your approver."
    @update:open="value => { if (!value && !props.cancellingId) emit('close') }"
  >
    <template #body>
      <p class="text-sm text-muted">
        This changes the request status and may restore unused leave or remove the work arrangement.
      </p>
      <UFormField
        v-if="requiresEarlyReturnReason"
        label="Early-return reason"
        required
        class="mt-4"
      >
        <UTextarea
          v-model="reason"
          class="w-full"
        />
      </UFormField>
    </template>
    <template #footer>
      <UButton
        color="neutral"
        variant="outline"
        :disabled="!!props.cancellingId"
        @click="emit('close')"
      >
        Keep request
      </UButton>
      <UButton
        color="error"
        :loading="!!props.cancellingId"
        :disabled="!!props.cancellingId || (requiresEarlyReturnReason && reason.trim().length < 3)"
        @click="emit('confirm')"
      >
        Confirm cancellation
      </UButton>
    </template>
  </UModal>
</template>
