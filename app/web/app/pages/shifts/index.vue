<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { Shift, ShiftAssignment } from '#shared/types/workforce'

useSeoMeta({ title: 'Shifts' })
const api = useHrmsApi()
const auth = useAuth()
const workspace = useWorkspace()
const definitionList = useListState({ status: 'ALL', sort_order: 'asc' }, 'shift_', { sortable: ['name', 'code', 'start_time'] })
const shiftStatus = definitionList.field('status')
const definitionActiveFilters = computed(() => shiftStatus.value !== 'ALL'
  ? [{ key: 'status', label: 'Status', value: shiftStatus.value === 'ACTIVE' ? 'Active' : 'Inactive', onClear: () => { shiftStatus.value = 'ALL' } }]
  : [])
const assignmentList = useListState({ status: 'ALL', sort_order: 'desc' }, 'assignment_', { sortable: ['effective_from', 'status'], preserve: ['tab'] })
const tabField = assignmentList.field('tab', 'definitions')
const tab = computed(() => tabField.value === 'assignments' ? 'assignments' : 'definitions')
const assignmentStatus = assignmentList.field('status')
const assignmentQuery = computed(() => ({
  ...assignmentList.query.value,
  employee_id: workspace.current.value === 'MY' ? auth.user.value?.employee_id : undefined,
  status: assignmentStatus.value === 'ALL' ? undefined : assignmentStatus.value
}))
// Shift definitions and employee assignments are authored in ERP and mirrored here.
const activeQuery = computed(() => JSON.stringify({
  tab: tab.value,
  query: tab.value === 'definitions'
    ? { ...definitionList.query.value, is_active: shiftStatus.value === 'ALL' ? undefined : shiftStatus.value === 'ACTIVE' }
    : assignmentQuery.value
}))
const dataKey = computed(() => `shift-workspace:${auth.user.value?.id ?? 'guest'}:${workspace.current.value}`)
const { data: rawData, pending, error, refresh } = await useAsyncData(dataKey, async (_app, { signal }) => {
  const selectedTab = tab.value
  if (selectedTab === 'definitions') {
    const shifts = await api.request<PaginatedResponse<Shift>>('shifts/', {
      signal,
      query: {
        ...definitionList.query.value,
        is_active: shiftStatus.value === 'ALL' ? undefined : shiftStatus.value === 'ACTIVE'
      }
    })
    return { tab: selectedTab, shifts: shifts.items, shiftPage: shifts, assignments: [] as ShiftAssignment[], assignmentPage: null as PaginatedResponse<ShiftAssignment> | null }
  }
  const assignments = await api.request<PaginatedResponse<ShiftAssignment>>('shifts/assignments', {
    signal, query: assignmentQuery.value
  })
  return { tab: selectedTab, shifts: [] as Shift[], shiftPage: null as PaginatedResponse<Shift> | null, assignments: assignments.items, assignmentPage: assignments }
}, { watch: [activeQuery, workspace.current] })
const retainedData = useRetainedData(rawData)
const data = computed(() => retainedData.value?.tab === tab.value ? retainedData.value : null)
const time = (value: string) => value?.slice(0, 5) || '—'
const scopeDescription = computed(() => workspace.current.value === 'MY'
  ? 'Review only your assigned shift and schedule history synchronized from ERP.'
  : workspace.current.value === 'TEAM'
    ? 'Review shift assignments for employees in your department.'
    : 'Review shift assignments for employees in your authorized HR scope.')
</script>

<template>
  <div class="people-page">
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(data)"
    />
    <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 class="mt-1 text-2xl font-semibold sm:text-3xl">
          Shifts
        </h1><p class="mt-2 text-sm text-muted">
          {{ scopeDescription }}
        </p>
      </div>
    </div>
    <PageCategoryTabs
      :active="tab"
      label="Shift management sections"
    >
      <button
        v-for="item in [{ key: 'definitions', label: 'Shift definitions', icon: 'i-lucide-clock-3' }, { key: 'assignments', label: 'Assignments', icon: 'i-lucide-calendar-range' }]"
        :key="item.key"
        type="button"
        class="flex items-center gap-2"
        :aria-pressed="tab === item.key"
        @click="tabField = item.key"
      >
        <UIcon
          :name="item.icon"
          aria-hidden="true"
        />{{ item.label }}
      </button>
    </PageCategoryTabs>
    <ListControls
      v-if="tab === 'definitions'"
      v-model:search="definitionList.search.value"
      :active="definitionList.active.value"
      :active-count="definitionList.activeCount.value"
      :active-filters="definitionActiveFilters"
      search-placeholder="Search shifts"
      @clear="definitionList.clear"
    >
      <UFormField label="Status">
        <USelect
          v-model="shiftStatus"
          :items="[{ label: 'All statuses', value: 'ALL' }, { label: 'Active', value: 'ACTIVE' }, { label: 'Inactive', value: 'INACTIVE' }]"
          class="w-full"
        />
      </UFormField>
    </ListControls>
    <ListControls
      v-else
      v-model:search="assignmentList.search.value"
      :active="assignmentList.active.value"
      :active-count="assignmentList.activeCount.value"
      search-placeholder="Search employee name or code"
      search-placeholder-mobile="Search employees"
      @clear="assignmentList.clear"
    >
      <UFormField label="Assignment status">
        <USelect
          v-model="assignmentStatus"
          :items="[{ label: 'All statuses', value: 'ALL' }, { label: 'Active', value: 'ACTIVE' }, { label: 'Inactive', value: 'INACTIVE' }, { label: 'Cancelled', value: 'CANCELLED' }]"
          class="w-full"
        />
      </UFormField>
    </ListControls>
    <UAlert
      v-if="error"
      class="mt-5"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      title="Updates could not be loaded"
      description="We couldn’t refresh shift details right now. Please try again in a moment."
      :actions="[{ label: 'Refresh shifts', onClick: () => refresh() }]"
    /><section
      v-if="pending && !data"
      class="people-card workforce-panel mt-5 overflow-hidden"
    >
      <ListSkeleton
        variant="table"
        :count="4"
      />
    </section><section
      v-else-if="tab === 'definitions'"
      class="people-card workforce-panel mt-5 overflow-hidden"
      :class="{ 'people-refetching': pending }"
    >
      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="item in data?.shifts"
          :key="item.id"
          class="p-4 mobile-record"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="flex min-w-0 items-center gap-3">
              <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-(--people-blue)"><UIcon name="i-lucide-clock-3" /></span>
              <div class="min-w-0">
                <h3 class="truncate font-semibold">
                  {{ item.name }}
                </h3>
                <p class="text-xs text-muted">
                  {{ item.code || 'No code' }} · {{ time(item.start_time) }} – {{ time(item.end_time) }}
                </p>
              </div>
            </div>
            <UBadge
              :color="item.is_active ? 'success' : 'neutral'"
              variant="soft"
              size="sm"
            >
              {{ item.is_active ? 'Active' : 'Inactive' }}
            </UBadge>
          </div>
          <div class="mt-3 flex flex-wrap gap-1.5">
            <UBadge
              color="neutral"
              variant="soft"
              size="xs"
            >
              {{ item.break_minutes }}m break
            </UBadge><UBadge
              v-if="item.is_cross_midnight"
              color="info"
              variant="soft"
              size="xs"
            >
              Night shift
            </UBadge><UBadge
              v-if="item.enable_auto_attendance"
              color="primary"
              variant="soft"
              size="xs"
            >
              Auto attendance
            </UBadge>
          </div>
        </article>
      </div>
      <div class="hidden overflow-x-auto md:block">
        <table class="people-table min-w-[740px]">
          <thead>
            <tr>
              <ListSortableTh
                label="Shift"
                column="name"
                :sort="definitionList.sort.value"
                @sort="definitionList.setSort"
              />
              <ListSortableTh
                label="Code"
                column="code"
                :sort="definitionList.sort.value"
                @sort="definitionList.setSort"
              />
              <ListSortableTh
                label="Timing"
                column="start_time"
                :sort="definitionList.sort.value"
                @sort="definitionList.setSort"
              />
              <th class="text-right">
                Break
              </th>
              <th>Options</th>
              <th class="text-right">
                Status
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in data?.shifts"
              :key="item.id"
            >
              <td class="font-semibold">
                {{ item.name }}
              </td>
              <td class="text-muted">
                {{ item.code || '—' }}
              </td>
              <td class="whitespace-nowrap">
                {{ time(item.start_time) }} – {{ time(item.end_time) }}
              </td>
              <td class="text-right">
                {{ item.break_minutes }}m
              </td>
              <td>
                <div class="flex flex-wrap gap-1">
                  <UBadge
                    v-if="item.is_cross_midnight"
                    color="info"
                    variant="soft"
                    size="xs"
                  >
                    Night shift
                  </UBadge>
                  <UBadge
                    v-if="item.enable_auto_attendance"
                    color="primary"
                    variant="soft"
                    size="xs"
                  >
                    Auto attendance
                  </UBadge>
                  <span
                    v-if="!item.is_cross_midnight && !item.enable_auto_attendance"
                    class="text-xs text-muted"
                  >—</span>
                </div>
              </td>
              <td class="text-right">
                <UBadge
                  :color="item.is_active ? 'success' : 'neutral'"
                  variant="soft"
                  size="sm"
                >
                  {{ item.is_active ? 'Active' : 'Inactive' }}
                </UBadge>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section><section
      v-else
      class="people-card workforce-panel mt-5 overflow-hidden"
    >
      <ListEmptyState
        v-if="!pending && !error && !data?.assignments.length"
        title="No shift assignments found"
        description="Assigned schedules appear here after they are synchronized from ERP."
        :filtered="assignmentList.active.value"
        @reset="assignmentList.clear"
      /><div
        v-if="data?.assignments.length"
        :class="{ 'people-refetching': pending }"
      >
        <div class="divide-y divide-(--people-border) md:hidden">
          <article
            v-for="item in data.assignments"
            :key="item.id"
            class="grid gap-3 p-4 mobile-record"
          >
            <div>
              <p class="font-semibold">
                {{ item.employee_name || `Employee #${item.employee_id}` }}
              </p><p class="mt-1 text-xs text-muted">
                {{ item.employee_code }}
              </p>
            </div><div>
              <p class="font-medium">
                {{ item.shift_name || `Shift #${item.shift_id}` }}
              </p><p class="mt-1 text-xs text-muted">
                From {{ item.effective_from }}<span v-if="item.effective_to"> to {{ item.effective_to }}</span>
              </p>
            </div><UBadge
              :color="item.status === 'ACTIVE' ? 'success' : 'neutral'"
              variant="soft"
              class="w-fit"
            >
              {{ item.status }}
            </UBadge>
          </article>
        </div>

        <div class="hidden overflow-x-auto md:block">
          <table class="people-table min-w-[680px]">
            <thead>
              <tr>
                <th>Employee</th>
                <th>Code</th>
                <th>Shift</th>
                <ListSortableTh
                  :sort="assignmentList.sort.value"
                  label="Effective"
                  column="effective_from"
                  @sort="assignmentList.setSort"
                />
                <ListSortableTh
                  :sort="assignmentList.sort.value"
                  label="Status"
                  column="status"
                  align="right"
                  @sort="assignmentList.setSort"
                />
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in data.assignments"
                :key="item.id"
              >
                <td class="font-semibold">
                  {{ item.employee_name || `Employee #${item.employee_id}` }}
                </td>
                <td class="text-muted">
                  {{ item.employee_code }}
                </td>
                <td>{{ item.shift_name || `Shift #${item.shift_id}` }}</td>
                <td>
                  {{ item.effective_from }}<span v-if="item.effective_to"> – {{ item.effective_to }}</span>
                </td>
                <td class="text-right">
                  <UBadge
                    :color="item.status === 'ACTIVE' ? 'success' : 'neutral'"
                    variant="soft"
                    size="sm"
                  >
                    {{ item.status }}
                  </UBadge>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
    <ListEmptyState
      v-if="tab === 'definitions' && !pending && !error && !data?.shifts.length"
      title="No shift definitions available"
      description="Active shift definitions appear here after they are synchronized from ERP."
    />
    <ListPagination
      v-if="data && tab === 'definitions'"
      v-model:page="definitionList.page.value"
      v-model:page-size="definitionList.pageSize.value"
      :total="data.shiftPage?.total || 0"
      :loading="pending"
    />
    <ListPagination
      v-else-if="data"
      v-model:page="assignmentList.page.value"
      v-model:page-size="assignmentList.pageSize.value"
      :total="data.assignmentPage?.total || 0"
      :loading="pending"
    />
  </div>
</template>
