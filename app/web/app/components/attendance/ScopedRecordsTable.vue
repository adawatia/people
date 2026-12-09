<script setup lang="ts">
import type { AttendanceRecord } from '#shared/types/attendance'
import type { PaginatedResponse } from '#shared/types/pagination'
import type { ListSort } from '~/composables/useListState'

const props = defineProps<{
  records: PaginatedResponse<AttendanceRecord> | null | undefined
  pending: boolean
  error: unknown
  monthLabel: string
  sort: ListSort
  filtered: boolean
}>()

const emit = defineEmits<{
  refresh: []
  reset: []
  sort: [sort: ListSort]
}>()

const { formatDuration } = useFormatting()
</script>

<template>
  <section class="people-card workforce-panel mt-7 overflow-hidden">
    <div
      v-if="props.pending && !props.records"
      class="space-y-3 p-5"
    >
      <USkeleton
        v-for="index in 6"
        :key="index"
        class="h-14 w-full"
      />
    </div>
    <UAlert
      v-else-if="props.error"
      class="m-5"
      color="warning"
      variant="soft"
      title="Attendance records could not be loaded"
      description="Refresh to try again. Results are limited by your server-assigned scope."
      :actions="[{ label: 'Refresh', onClick: () => emit('refresh') }]"
    />
    <div
      v-else-if="props.records?.items.length"
      class="overflow-x-auto"
      :class="{ 'people-refetching': props.pending }"
    >
      <div
        class="hidden overflow-x-auto md:block"
        tabindex="0"
        aria-label="Attendance records table"
      >
        <table class="people-table min-w-[680px]">
          <thead>
            <tr>
              <th>
                Employee ID
              </th>
              <ListSortableTh
                :sort="sort"
                label="Date"
                column="attendance_date"
                @sort="emit('sort', $event)"
              />
              <ListSortableTh
                :sort="sort"
                label="Status"
                column="status"
                @sort="emit('sort', $event)"
              />
              <th class="text-right">
                Worked
              </th>
              <th class="text-right">
                Overtime
              </th>
              <th>
                Exceptions
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="record in props.records?.items"
              :key="record.id"
            >
              <td class="font-semibold">
                #{{ record.employee_id }}
              </td>
              <td>
                {{ record.attendance_date }}
              </td>
              <td>
                <AttendanceStatusBadge :status="record.status" />
              </td>
              <td class="text-right">
                {{ formatDuration(record.worked_minutes) }}
              </td>
              <td class="text-right">
                {{ formatDuration(record.overtime_minutes) }}
              </td>
              <td class="px-5 py-4 text-muted">
                {{ [record.late_minutes ? `${record.late_minutes}m late` : '', record.early_exit_minutes ? `${record.early_exit_minutes}m early` : ''].filter(Boolean).join(' · ') || '—' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="record in props.records?.items"
          :key="record.id"
          class="p-5 mobile-record"
        >
          <div class="mobile-record-heading flex items-start justify-between gap-3">
            <h3 class="font-semibold">
              Employee #{{ record.employee_id }}
            </h3>
            <AttendanceStatusBadge :status="record.status" />
          </div>
          <dl class="mobile-record-facts mt-4 grid grid-cols-2 gap-4 text-sm">
            <div>
              <dt class="text-xs text-muted">
                Date
              </dt>
              <dd class="mt-1">
                {{ record.attendance_date }}
              </dd>
            </div>
            <div>
              <dt class="text-xs text-muted">
                Worked
              </dt>
              <dd class="mt-1 tabular-nums">
                {{ formatDuration(record.worked_minutes) }}
              </dd>
            </div>
            <div>
              <dt class="text-xs text-muted">
                Overtime
              </dt>
              <dd class="mt-1 tabular-nums">
                {{ formatDuration(record.overtime_minutes) }}
              </dd>
            </div>
            <div>
              <dt class="text-xs text-muted">
                Exceptions
              </dt>
              <dd class="mt-1">
                {{ [record.late_minutes ? `${record.late_minutes}m late` : '', record.early_exit_minutes ? `${record.early_exit_minutes}m early` : ''].filter(Boolean).join(' · ') || '—' }}
              </dd>
            </div>
          </dl>
        </article>
      </div>
      <p class="border-t border-[var(--people-border)] px-5 py-3 text-xs text-muted">
        Showing {{ props.records?.items.length || 0 }} of {{ props.records?.total || 0 }} records for {{ props.monthLabel }}. Use Reports for aggregated attendance analysis.
      </p>
    </div>
    <ListEmptyState
      v-else
      title="No attendance records found"
      :description="`No attendance records are visible in this scope for ${props.monthLabel}.`"
      :filtered="filtered"
      @reset="emit('reset')"
    />
  </section>
</template>
