<script setup lang="ts">
const props = defineProps<{
  open: boolean
  cancellingId: number | null
}>()

const emit = defineEmits<{
  close: []
  confirm: []
}>()
</script>

<template>
  <UModal
    class="people-form-modal"
    :open="props.open"
    title="Cancel request"
    description="Confirm cancellation. The work arrangement will no longer apply."
    @update:open="value => { if (!value && !props.cancellingId) emit('close') }"
  >
    <template #body>
      <p class="text-sm text-muted">
        This cancels the request and removes any approved work arrangement for its dates.
      </p>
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
        :disabled="!!props.cancellingId"
        @click="emit('confirm')"
      >
        Confirm cancellation
      </UButton>
    </template>
  </UModal>
</template>
