<script setup lang="ts">
import type { OvertimePage, OvertimeSummary } from '#shared/types/overtime'

const chartTheme = useChartTheme()

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.overtime') })
const auth = useAuth()
const workspace = useWorkspace()
const api = useHrmsApi()
const toast = useToast()

function copyOvertimeId(id: number) {
  if (import.meta.client) {
    navigator.clipboard?.writeText(String(id))
    toast.add({ title: `Copied reference #${id}`, color: 'success' })
  }
}
const employeeId = computed(() => auth.user.value?.employee_id)
const selfService = computed(() => workspace.current.value === 'MY')
const list = useListState({ month: new Date().toISOString().slice(0, 7), status: 'ALL', sort_order: 'desc' })
const selectedMonth = list.field('month')
const statusFilter = list.field('status')
const search = list.search
const { data: rawData, pending, error, refresh } = await useAsyncData('my-overtime', async (_app, { signal }) => {
  if (selfService.value && !employeeId.value) return null
  const parts = selectedMonth.value.split('-').map(Number)
  const hasMonth = /^\d{4}-(0[1-9]|1[0-2])$/.test(selectedMonth.value)
  const summaryRequest = selfService.value && employeeId.value && hasMonth
    ? api.request<OvertimeSummary>(`overtime/employee/${employeeId.value}/summary`, { query: { year: parts[0], month: parts[1] } })
    : Promise.resolve(null)
  const recordsRequest = api.request<OvertimePage>('overtime/', {
    signal, query: {
      employee_id: selfService.value ? employeeId.value : undefined,
      ...list.query.value,
      status: statusFilter.value === 'ALL' ? undefined : statusFilter.value,
      from_date: hasMonth ? `${selectedMonth.value}-01` : undefined,
      to_date: hasMonth ? `${selectedMonth.value}-${new Date(parts[0]!, parts[1]!, 0).getDate()}` : undefined
    }
  })
  const [summary, records] = await Promise.all([summaryRequest, recordsRequest])
  return { summary, records }
}, { watch: [employeeId, selectedMonth, selfService, statusFilter, list.query] })
const data = useRetainedData(rawData)
const filtered = computed(() => data.value?.records.items || [])
const hours = (minutes?: number | null) => typeof minutes === 'number' && !Number.isNaN(minutes) ? `${Math.floor(minutes / 60)}h ${minutes % 60}m` : '0h 0m'
const overtimeChartOption = computed<ECOption>(() => ({
  backgroundColor: 'transparent',
  animation: false,
  textStyle: { color: chartTheme.value ? '#a6adc8' : '#617168' },
  tooltip: { confine: true, trigger: 'axis', valueFormatter: value => `${value} hours` },
  grid: { top: 20, right: 16, bottom: 28, left: 42 },
  xAxis: { type: 'category', data: ['Calculated', 'Approved'] },
  yAxis: { type: 'value', name: 'Hours' },
  series: [{
    name: 'Overtime',
    type: 'bar',
    barMaxWidth: 64,
    data: [
      { value: Number(((data.value?.summary?.total_calculated_minutes || 0) / 60).toFixed(1)), itemStyle: { color: chartTheme.value ? '#94e2d5' : '#287448' } },
      { value: Number(((data.value?.summary?.total_approved_minutes || 0) / 60).toFixed(1)), itemStyle: { color: chartTheme.value ? '#a6e3a1' : '#1d613a' } }
    ]
  }]
}))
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
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ selfService ? 'My overtime' : 'Overtime records' }}
        </h1><p class="mt-2 text-sm text-muted">
          {{ selfService ? 'Review your calculated hours and approval status.' : 'Review overtime records within your authorized scope.' }}
        </p>
      </div>
      <div class="flex flex-wrap items-end gap-2">
        <UFormField label="Month">
          <UInput
            v-model="selectedMonth"
            type="month"
            min="2000-01"
            max="2100-12"
            aria-label="Overtime month"
            icon="i-lucide-calendar-range"
            class="w-full sm:w-48"
          />
        </UFormField>
        <UButton
          v-if="list.active.value"
          variant="outline"
          color="neutral"
          icon="i-lucide-rotate-ccw"
          @click="list.clear"
        >
          Reset filters
        </UButton>
      </div>
    </div>
    <UAlert
      v-if="selfService && !employeeId"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-user-round-x"
      title="No employee profile is linked"
    />
    <UAlert
      v-else-if="error"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      title="Updates could not be loaded"
      description="We couldn’t refresh your overtime details right now. Please try again in a moment."
      :actions="[{ label: 'Refresh overtime', onClick: () => refresh() }]"
    />
    <template v-if="(selfService ? employeeId : true) && (data || pending)">
      <DashboardSummary
        v-if="selfService"
        label="Overtime summary"
        class="mt-6"
        variant="compact"
        :pending="pending"
        :unavailable="!data?.summary"
        :items="[
          { label: 'Calculated', value: hours(data?.summary?.total_calculated_minutes || 0), icon: 'i-lucide-timer' },
          { label: 'Approved', value: hours(data?.summary?.total_approved_minutes || 0), icon: 'i-lucide-circle-check' },
          { label: 'Pending reviews', value: data?.summary?.pending_count || 0, icon: 'i-lucide-hourglass' }
        ]"
      />
      <section
        v-if="selfService"
        class="people-card mt-7 p-5 sm:px-6"
      >
        <h3 class="font-semibold">
          Overtime hours
        </h3>
        <p class="mt-1 text-sm text-muted">
          Calculated hours compared with approved hours for the selected month.
        </p>
        <ClientOnly>
          <VChart
            :theme="chartTheme"
            class="mt-4 h-56 w-full"
            :option="overtimeChartOption"
            autoresize
            aria-label="Calculated and approved overtime hours comparison"
          />
          <template #fallback>
            <USkeleton class="mt-4 h-56 w-full" />
          </template>
        </ClientOnly>
      </section>
      <section class="people-card mt-7 overflow-hidden">
        <div class="flex flex-col gap-4 border-b border-(--people-border) p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h3 class="font-semibold">
              Overtime records
            </h3><p class="mt-1 text-sm text-muted">
              Calculated from processed attendance
            </p>
          </div>
        </div>
        <ListControls
          v-model:search="search"
          v-model:sort-by="list.sortBy.value"
          v-model:sort-order="list.sortOrder.value"
          :active="list.active.value"
          :sorts="[{ label: 'Attendance date', value: 'attendance_date' }, { label: 'Status', value: 'status' }]"
          :search-placeholder="selfService ? 'Search overtime' : 'Search name or code'"
          table-sorted
          @clear="list.clear"
        >
          <template #quick>
            <UButton
              v-for="option in ['ALL', 'PENDING', 'APPROVED', 'REJECTED']"
              :key="option"
              size="sm"
              :variant="statusFilter === option ? 'soft' : 'ghost'"
              :color="statusFilter === option ? 'primary' : 'neutral'"
              :aria-pressed="statusFilter === option"
              @click="statusFilter = option"
            >
              {{ option === 'ALL' ? 'All statuses' : option.charAt(0) + option.slice(1).toLowerCase() }}
            </UButton>
          </template>
        </ListControls>
        <ListSkeleton
          v-if="pending && !data"
          variant="rows"
          :count="4"
        />
        <ListEmptyState
          v-else-if="!error && !filtered.length"
          title="No overtime records"
          description="Processed overtime records appear here when they are available."
          :filtered="list.active.value"
          icon="i-lucide-timer-off"
          @reset="list.clear"
        />
        <div
          v-else-if="filtered.length"
          :class="{ 'people-refetching': pending }"
        >
          <div class="divide-y divide-(--people-border) md:hidden">
            <article
              v-for="item in filtered"
              :key="item.id"
              class="grid gap-4 p-4"
            >
              <div>
                <p class="font-medium">
                  {{ selfService ? item.attendance_date || `Attendance record #${item.attendance_record_id}` : item.employee_name || `Employee #${item.employee_id}` }}
                </p><p class="mt-1 text-xs text-muted">
                  {{ item.employee_code }} · {{ item.attendance_date }} · Reference #{{ item.id }}
                </p>
              </div><div class="grid grid-cols-2 gap-5 text-sm">
                <div>
                  <p class="text-xs text-muted">
                    Calculated
                  </p><p class="mt-1 font-semibold tabular-nums">
                    {{ hours(item.calculated_minutes) }}
                  </p>
                </div><div>
                  <p class="text-xs text-muted">
                    Approved
                  </p><p class="mt-1 font-semibold tabular-nums">
                    {{ hours(item.approved_minutes) }}
                  </p>
                </div>
              </div><div class="flex flex-wrap items-center justify-end gap-1.5">
                <ApprovalTrail :summary="item.approval_summary" />
                <StatusBadge :status="item.status" />
                <UDropdownMenu
                  :items="[[
                    ...(!selfService ? [{ label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) }] : []),
                    { label: `Copy reference #${item.id}`, icon: 'i-lucide-copy', onSelect: () => copyOvertimeId(item.id) }
                  ]]"
                  :content="{ align: 'end' }"
                >
                  <UTooltip :text="t('workflow.actions.moreOptions')">
                    <UButton
                      icon="i-lucide-ellipsis-vertical"
                      color="neutral"
                      variant="ghost"
                      size="xs"
                      :aria-label="t('workflow.actions.moreOptions')"
                    />
                  </UTooltip>
                </UDropdownMenu>
              </div><p
                v-if="item.rejection_reason"
                class="text-sm text-error"
              >
                {{ item.rejection_reason }}
              </p>
            </article>
          </div>

          <div class="hidden overflow-x-auto md:block">
            <table class="people-table min-w-[740px]">
              <thead>
                <tr>
                  <th>{{ selfService ? 'Reference' : 'Employee' }}</th>
                  <ListSortableTh
                    v-model:sort-by="list.sortBy.value"
                    v-model:sort-order="list.sortOrder.value"
                    label="Date"
                    column="attendance_date"
                  />
                  <th class="text-right">
                    Calculated
                  </th>
                  <th class="text-right">
                    Approved
                  </th>
                  <ListSortableTh
                    v-model:sort-by="list.sortBy.value"
                    v-model:sort-order="list.sortOrder.value"
                    label="Status"
                    column="status"
                  />
                  <th class="text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="item in filtered"
                  :key="item.id"
                >
                  <td>
                    <p class="font-semibold">
                      {{ selfService ? `#${item.id}` : item.employee_name || `Employee #${item.employee_id}` }}
                    </p>
                    <p class="text-xs text-muted">
                      {{ selfService ? `Attendance #${item.attendance_record_id}` : `${item.employee_code || ''} · #${item.id}` }}
                    </p>
                  </td>
                  <td>{{ item.attendance_date }}</td>
                  <td class="text-right font-medium">
                    {{ hours(item.calculated_minutes) }}
                  </td>
                  <td class="text-right font-medium">
                    {{ hours(item.approved_minutes) }}
                  </td>
                  <td>
                    <div class="flex items-center gap-1.5">
                      <StatusBadge :status="item.status" />
                      <ApprovalTrail :summary="item.approval_summary" />
                    </div>
                  </td>
                  <td class="text-right">
                    <UDropdownMenu
                      :items="[[
                        ...(!selfService ? [{ label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) }] : []),
                        { label: `Copy reference #${item.id}`, icon: 'i-lucide-copy', onSelect: () => copyOvertimeId(item.id) }
                      ]]"
                      :content="{ align: 'end' }"
                    >
                      <UTooltip :text="t('workflow.actions.moreOptions')">
                        <UButton
                          icon="i-lucide-ellipsis-vertical"
                          color="neutral"
                          variant="ghost"
                          size="xs"
                          :aria-label="t('workflow.actions.moreOptions')"
                        />
                      </UTooltip>
                    </UDropdownMenu>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </template>
    <ListPagination
      v-if="data?.records"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="data?.records?.total || 0"
      :total-pages="data?.records?.total_pages"
      :loading="pending"
    />
  </div>
</template>
