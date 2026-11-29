<script setup lang="ts">
import type { OwnerExceptionResponse } from '#shared/types/dashboard'

const open = defineModel<boolean>('open', { default: false })

const props = defineProps<{
  title: string
  selectedDayLabel: string
  exceptions: OwnerExceptionResponse | null | undefined
  pending: boolean
  error: unknown
  page: number
}>()

const emit = defineEmits<{
  retry: []
  changePage: [delta: number]
}>()
</script>

<template>
  <UModal
    v-model:open="open"
    :title="props.title"
    :description="`Employee exception drill-down · ${props.selectedDayLabel}`"
    close
    :ui="{ close: 'min-h-11 min-w-11', body: 'max-h-[70dvh] overflow-y-auto' }"
  >
    <template #close>
      <UButton
        icon="i-lucide-x"
        color="neutral"
        variant="ghost"
        aria-label="Close exceptions"
        class="min-h-11 min-w-11"
        @click="open = false"
      />
    </template>
    <template #body>
      <div
        class="dashboard-exceptions"
        :aria-busy="props.pending"
      >
        <div
          v-if="props.pending"
          class="space-y-3"
        >
          <p
            role="status"
            class="dashboard-sync"
          >
            Loading employees…
          </p>
          <USkeleton
            v-for="i in 3"
            :key="i"
            class="h-16 w-full"
          />
        </div>
        <UAlert
          v-else-if="props.error"
          title="Employee exceptions could not be loaded"
          color="error"
          :actions="[{ label: 'Retry exceptions', onClick: () => emit('retry') }]"
        />
        <div
          v-else-if="!props.exceptions?.items.length"
          class="dashboard-empty"
        >
          <p>No employees match this exception.</p>
        </div>
        <template v-else>
          <NuxtLink
            v-for="employee in props.exceptions.items"
            :key="employee.id"
            :to="`/employees/${employee.id}`"
            class="dashboard-exception-link"
          >
            <p>{{ employee.full_name || `${employee.first_name} ${employee.last_name || ''}` }}</p>
            <small>{{ employee.employee_code }} · {{ employee.department_name || 'No department' }} · {{ employee.unit_name || 'No unit' }}</small>
          </NuxtLink>
        </template>
        <div
          v-if="props.exceptions && !props.error"
          class="dashboard-pagination"
        >
          <p>Page {{ props.exceptions.page }} of {{ props.exceptions.total_pages || 1 }} · {{ props.exceptions.total }} employees</p>
          <div>
            <UButton
              color="neutral"
              variant="outline"
              :disabled="props.pending || props.page <= 1"
              @click="emit('changePage', -1)"
            >
              Previous
            </UButton>
            <UButton
              color="neutral"
              variant="outline"
              :disabled="props.pending || props.page >= props.exceptions.total_pages"
              @click="emit('changePage', 1)"
            >
              Next
            </UButton>
          </div>
        </div>
      </div>
    </template>
  </UModal>
</template>
