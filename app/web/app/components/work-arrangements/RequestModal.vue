<script setup lang="ts">
import type { WorkArrangementType } from '#shared/types/work-arrangement'

const open = defineModel<boolean>('open', { default: false })
const form = defineModel<{
  arrangement_type: WorkArrangementType
  from_date: string
  to_date: string
  reason: string
  destination_location: string
  contact_phone: string
}>('form', { required: true })

const props = defineProps<{
  typeLabel: string
  requestDays: number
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
    title="Request work from home"
    description="Provide the dates and context for your approver."
  >
    <template #body>
      <div class="mt-6 grid gap-5 sm:grid-cols-2">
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
          :error="props.requestDays <= 0 ? 'Enter a valid date range with end on or after start.' : undefined"
          required
        >
          <UInput
            v-model="form.to_date"
            class="w-full"
            type="date"
            size="xl"
            :min="form.from_date"
          />
        </UFormField>
        <UFormField
          class="sm:col-span-2"
          label="Contact phone"
          help="Optional number where you can be reached during this arrangement."
        >
          <UInput
            v-model="form.contact_phone"
            class="w-full"
            size="xl"
            type="tel"
            icon="i-lucide-phone"
          />
        </UFormField>
        <UFormField
          class="sm:col-span-2"
          label="Reason"
          :error="form.reason && form.reason.trim().length < 5 ? 'Enter at least 5 characters.' : undefined"
          required
        >
          <UTextarea
            v-model="form.reason"
            class="w-full"
            :rows="4"
            placeholder="Explain the business or personal context for your approver."
          />
        </UFormField>
      </div>
      <div class="mt-5 rounded-2xl bg-[var(--people-forest)] p-4 text-sm">
        <span class="font-semibold">{{ props.requestDays }} day{{ props.requestDays === 1 ? '' : 's' }}</span>
        <span class="ml-2 text-muted">requested as {{ props.typeLabel.toLowerCase() }}</span>
      </div>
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
