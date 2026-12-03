<script setup lang="ts">
const props = defineProps<{
  open: boolean
  requestLabel: string
  busy: boolean
}>()

const reason = defineModel<string>('reason', { default: '' })

const emit = defineEmits<{
  close: []
  confirm: []
}>()
</script>

<template>
  <UModal
    class="people-form-modal"
    :open="props.open"
    :title="`Reject ${props.requestLabel}`"
    description="The employee will see this explanation with the rejected request."
    @update:open="value => { if (!value) emit('close') }"
  >
    <template #body>
      <section class="w-full space-y-4">
        <UFormField
          label="Rejection reason"
          :error="reason && reason.trim().length < 3 ? 'Enter at least 3 characters.' : undefined"
          required
        >
          <UTextarea
            v-model="reason"
            class="w-full"
            :rows="4"
            placeholder="Explain why this request cannot be approved."
          />
        </UFormField>
        <div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <UButton
            color="neutral"
            variant="soft"
            @click="emit('close')"
          >
            Keep waiting
          </UButton>
          <UButton
            color="error"
            icon="i-lucide-circle-x"
            :loading="props.busy"
            :disabled="props.busy || reason.trim().length < 3"
            @click="emit('confirm')"
          >
            Confirm rejection
          </UButton>
        </div>
      </section>
    </template>
  </UModal>
</template>
