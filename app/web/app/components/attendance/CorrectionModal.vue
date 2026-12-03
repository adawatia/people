<script setup lang="ts">
const correction = defineModel<{
  requested_punch_in: string
  requested_punch_out: string
  reason: string
}>('correction', { required: true })

const props = defineProps<{
  open: boolean
  loading: boolean
}>()

const emit = defineEmits<{
  close: []
  submit: []
}>()
</script>

<template>
  <UModal
    class="people-form-modal"
    :open="props.open"
    title="Request attendance correction"
    description="Correct the punches and explain what happened."
    @update:open="value => { if (!value) emit('close') }"
  >
    <template #body>
      <div class="mt-6 grid gap-4 sm:grid-cols-2">
        <UFormField label="Correct punch in">
          <UInput
            v-model="correction.requested_punch_in"
            class="w-full"
            type="time"
            size="lg"
          />
        </UFormField>
        <UFormField label="Correct punch out">
          <UInput
            v-model="correction.requested_punch_out"
            class="w-full"
            type="time"
            size="lg"
          />
        </UFormField>
      </div>
      <UFormField
        class="mt-4"
        label="Reason"
        help="Explain what happened so your approver has enough context."
        required
      >
        <UTextarea
          v-model="correction.reason"
          class="w-full"
          :rows="4"
          placeholder="For example: I forgot to check out after the client meeting."
        />
      </UFormField>
      <UAlert
        v-if="correction.reason && correction.reason.trim().length < 5"
        class="mt-4"
        color="warning"
        variant="soft"
        description="Please add a little more detail."
      />
    </template>
    <template #footer>
      <div class="form-actions">
        <UButton
          color="neutral"
          variant="soft"
          @click="emit('close')"
        >
          Cancel
        </UButton>
        <UButton
          icon="i-lucide-send"
          :loading="props.loading"
          :disabled="props.loading || correction.reason.trim().length < 5"
          @click="emit('submit')"
        >
          Submit request
        </UButton>
      </div>
    </template>
  </UModal>
</template>
