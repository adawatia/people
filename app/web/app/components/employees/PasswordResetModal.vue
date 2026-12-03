<script setup lang="ts">
import type { HrPasswordResetResponse } from '#shared/types/auth'
import type { Employee } from '#shared/types/employee'

const props = defineProps<{ employee: Employee }>()
const emit = defineEmits<{ close: [] }>()
const api = useHrmsApi()
const toast = useToast()
const { canResetEmployee } = useHrPasswordReset()
const allowed = computed(() => canResetEmployee(props.employee.id))
const temporaryPassword = ref('')
const confirmation = ref('')
const passwordError = ref('')
const confirmationError = ref('')
const actionError = ref('')
const busy = ref(false)
const controller = new AbortController()
const formId = useId()
let disposed = false

const employeeName = computed(() => props.employee.full_name
  || [props.employee.first_name, props.employee.last_name].filter(Boolean).join(' '))

function clearPasswords() {
  temporaryPassword.value = ''
  confirmation.value = ''
}

function close() {
  if (busy.value) return
  clearPasswords()
  emit('close')
}

watch(allowed, (value) => {
  if (!value) {
    controller.abort()
    clearPasswords()
    emit('close')
  }
})

onBeforeUnmount(() => {
  disposed = true
  controller.abort()
  clearPasswords()
})

async function submit() {
  if (busy.value || !allowed.value) return
  passwordError.value = temporaryPassword.value ? '' : 'Enter a temporary password.'
  confirmationError.value = !confirmation.value
    ? 'Confirm the temporary password.'
    : confirmation.value !== temporaryPassword.value ? 'The passwords do not match.' : ''
  actionError.value = ''
  if (passwordError.value || confirmationError.value) return

  busy.value = true
  try {
    await api.request<HrPasswordResetResponse>(`auth/hr/employees/${props.employee.id}/password-reset`, {
      method: 'POST',
      body: { temporary_password: temporaryPassword.value },
      signal: controller.signal
    })
    if (disposed || controller.signal.aborted) return
    clearPasswords()
    toast.add({
      title: 'Temporary password set',
      description: `Share the password privately with ${employeeName.value}. They must change it after login.`,
      color: 'success'
    })
    emit('close')
  } catch (error) {
    if (disposed || controller.signal.aborted) return
    const status = (error as { statusCode?: number, status?: number }).statusCode
      ?? (error as { status?: number }).status
    if (status === 400 || status === 422) {
      passwordError.value = extractApiError(error, 'This password does not meet the password policy.')
    } else if (status === 403) {
      actionError.value = 'You no longer have permission to reset this employee’s password. Close this dialog and refresh the employee list.'
    } else if (status === 404) {
      actionError.value = 'This employee or their login account could not be found. Contact your administrator.'
    } else if (status !== 401) {
      actionError.value = 'Could not confirm the password reset. Please try again. If the request reached the server, the temporary password may already have been set.'
    }
  } finally {
    if (!disposed) busy.value = false
  }
}
</script>

<template>
  <UModal
    class="people-form-modal"
    :open="allowed"
    title="Reset employee password"
    description="Set a temporary password for the selected employee."
    :dismissible="!busy"
    :close="!busy"
    @update:open="value => { if (!value) close() }"
  >
    <template #body>
      <form
        :id="formId"
        class="space-y-5"
        novalidate
        :aria-busy="busy"
        @submit.prevent="submit"
      >
        <div>
          <p class="font-semibold text-default">
            {{ employeeName }}
          </p>
          <p class="mt-1 text-sm text-muted">
            {{ employee.employee_code }}
          </p>
          <p class="mt-1 text-sm text-muted">
            {{ employee.unit_name || 'No unit' }} · {{ employee.department_name || 'No department' }}
          </p>
        </div>
        <p class="text-sm leading-6 text-muted">
          Sets a temporary password, revokes existing refresh sessions, and requires the employee to change their password after login. Share it privately with the employee.
        </p>
        <UFormField
          label="Temporary password"
          name="temporary_password"
          :error="passwordError || undefined"
          required
        >
          <AuthPasswordInput
            v-model="temporaryPassword"
            autocomplete="new-password"
            :disabled="busy"
            autofocus
          />
        </UFormField>
        <UFormField
          label="Confirm temporary password"
          name="confirmation"
          :error="confirmationError || undefined"
          required
        >
          <AuthPasswordInput
            v-model="confirmation"
            autocomplete="new-password"
            :disabled="busy"
          />
        </UFormField>
        <UAlert
          v-if="actionError"
          color="error"
          title="Password reset could not be completed"
          :description="actionError"
          role="alert"
        />
      </form>
    </template>
    <template #footer>
      <div class="flex w-full flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="busy"
          @click="close"
        >
          Cancel
        </UButton>
        <UButton
          type="submit"
          :form="formId"
          :loading="busy"
          :disabled="busy"
          icon="i-lucide-key-round"
        >
          Set temporary password
        </UButton>
      </div>
    </template>
  </UModal>
</template>
