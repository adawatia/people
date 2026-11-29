<script setup lang="ts">
import type { AttendanceMatrix, AttendanceReportRow, LeaveSummary } from '#shared/types/report'

const { t } = useI18n()
useSeoMeta({ title: () => t('reports.title') })

const chartTheme = useChartTheme()
const api = useHrmsApi()
const list = useListState({ sort_order: 'asc' })
const auth = useAuth()
const workspace = useWorkspace()

const canAttendanceReport = computed(() => auth.hasPermission('reports.attendance'))
const canLeaveReport = computed(() => auth.hasPermission('reports.leave'))
const tab = ref<'attendance' | 'leave'>(canAttendanceReport.value ? 'attendance' : 'leave')
const defaultMonth = localDateKey().slice(0, 7)
const defaultYear = String(new Date().getFullYear())
const month = list.field('month', defaultMonth)
const year = computed({
  get: () => Number(list.field('year', defaultYear).value) || new Date().getFullYear(),
  set: (value) => {
    const parsed = Number(value)
    if (Number.isInteger(parsed) && parsed >= 2000 && parsed <= 2100) {
      void list.update({ year: parsed })
    }
  }
})

const dataKey = computed(() => `reports:${auth.user.value?.id ?? 'guest'}:${workspace.current.value}:${tab.value}`)
const { data: rawData, pending, error, refresh } = await useAsyncData(dataKey, async (_app, { signal }) => {
  if (tab.value === 'attendance') {
    if (!canAttendanceReport.value) return { attendance: null, leave: null }
    const validMonth = /^\d{4}-\d{2}$/.test(month.value) ? month.value : defaultMonth
    const [yearValue, monthValue] = validMonth.split('-').map(Number)
    return {
      attendance: await api.request<AttendanceMatrix>('reports/attendance-matrix', {
        signal,
        query: { ...list.query.value, year: yearValue, month: monthValue }
      }),
      leave: null
    }
  }
  if (!canLeaveReport.value) return { attendance: null, leave: null }
  return {
    attendance: null,
    leave: await api.request<LeaveSummary>('reports/leave-summary', {
      signal,
      query: { ...list.query.value, year: year.value }
    })
  }
}, { watch: [tab, month, year, list.query] })

const data = useRetainedData(rawData)

const days = computed(() => Array.from({ length: data.value?.attendance?.total_days_in_month || 0 }, (_, index) => index + 1))

const STATUS_LEGEND = ['P', 'A', 'L', 'HD', 'WFH', 'WO', 'H'] as const

const statusClass = (value?: string) => ({
  P: 'bg-[var(--people-mint)] text-[var(--people-mint-ink)]',
  A: 'bg-[var(--people-rose)] text-[var(--people-rose-ink)]',
  L: 'bg-[var(--people-lavender)] text-[var(--people-lavender-ink)]',
  HD: 'bg-[var(--people-yellow)] text-[var(--people-yellow-ink)]',
  WFH: 'bg-[var(--people-blue)] text-[var(--people-blue-ink)]',
  WO: 'bg-[var(--people-canvas)] text-muted border border-[var(--people-border)]',
  H: 'bg-[var(--people-peach)] text-[var(--people-peach-ink)]'
}[value || ''] || 'text-muted')

function statusLabel(code?: string) {
  if (!code) return t('reports.statuses.NONE')
  return ['P', 'A', 'L', 'HD', 'WFH', 'WO', 'H'].includes(code)
    ? t(`reports.statuses.${code}`)
    : code
}

function employeeTooltip(row: AttendanceReportRow) {
  const dept = row.department_name || '—'
  return `${row.employee_name} (${row.employee_code}) · ${dept}`
}

function dayTooltip(day: number, code?: string) {
  return t('reports.dayTooltip', { day, status: statusLabel(code) })
}

function summaryTooltip(row: AttendanceReportRow) {
  return t('reports.summaryExtra', {
    late: row.total_late_minutes,
    ot: row.total_overtime_minutes
  })
}

const leaveChartOption = computed<ECOption>(() => {
  const totals = new Map<string, { allocated: number, used: number, pending: number }>()
  for (const row of data.value?.leave?.breakdown || []) {
    const current = totals.get(row.leave_type_name) || { allocated: 0, used: 0, pending: 0 }
    current.allocated += row.allocated
    current.used += row.used
    current.pending += row.pending
    totals.set(row.leave_type_name, current)
  }
  const types = [...totals.keys()]
  return {
    backgroundColor: 'transparent',
    animation: false,
    textStyle: { color: chartTheme.value ? '#a6adc8' : '#665e70' },
    tooltip: { confine: true, trigger: 'axis' },
    legend: { bottom: 0 },
    grid: { top: 28, right: 20, bottom: 48, left: 42 },
    xAxis: { type: 'category', data: types, axisLabel: { interval: 0, rotate: types.length > 4 ? 25 : 0 } },
    yAxis: { type: 'value', name: t('reports.daysUnit') },
    series: [
      {
        name: t('reports.columns.allocated'),
        type: 'bar',
        data: types.map(type => totals.get(type)?.allocated || 0),
        itemStyle: { color: chartTheme.value ? '#cba6f7' : '#5637a5' }
      },
      {
        name: t('reports.columns.used'),
        type: 'bar',
        data: types.map(type => totals.get(type)?.used || 0),
        itemStyle: { color: chartTheme.value ? '#a6e3a1' : '#226747' }
      },
      {
        name: t('reports.columns.pending'),
        type: 'bar',
        data: types.map(type => totals.get(type)?.pending || 0),
        itemStyle: { color: chartTheme.value ? '#f9e2af' : '#805900' }
      }
    ]
  }
})
</script>

<template>
  <div class="people-page">
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(tab === 'attendance' ? data?.attendance : data?.leave)"
    />

    <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 class="mt-1 text-2xl font-semibold sm:text-3xl">
          {{ t('reports.title') }}
        </h1>
        <p class="mt-1.5 text-sm text-muted">
          {{ t('reports.subtitle') }}
        </p>
      </div>
      <UFormField :label="tab === 'attendance' ? t('reports.fields.month') : t('reports.fields.year')">
        <UInput
          v-if="tab === 'attendance'"
          v-model="month"
          type="month"
          icon="i-lucide-calendar-range"
        />
        <UInput
          v-else
          v-model.number="year"
          type="number"
          :min="2020"
          :max="2100"
          icon="i-lucide-calendar"
        />
      </UFormField>
    </div>

    <div
      data-page-tabs
      class="mt-6 flex gap-2 border-b border-[var(--people-border)]"
    >
      <button
        v-if="auth.hasPermission('reports.attendance')"
        type="button"
        class="min-h-10 border-b-2 px-3 text-sm font-semibold"
        :class="tab === 'attendance' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="tab === 'attendance'"
        @click="tab = 'attendance'"
      >
        {{ t('reports.tabs.attendance') }}
      </button>
      <button
        v-if="auth.hasPermission('reports.leave')"
        type="button"
        class="min-h-10 border-b-2 px-3 text-sm font-semibold"
        :class="tab === 'leave' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="tab === 'leave'"
        @click="tab = 'leave'"
      >
        {{ t('reports.tabs.leave') }}
      </button>
    </div>

    <ListControls
      v-model:search="list.search.value"
      v-model:sort-by="list.sortBy.value"
      v-model:sort-order="list.sortOrder.value"
      :active="list.active.value"
      :sorts="[
        { label: t('reports.sorts.employeeCode'), value: 'employee_code' },
        { label: t('reports.sorts.name'), value: 'name' }
      ]"
      :search-placeholder="t('reports.searchPlaceholder')"
      @clear="list.clear"
    />

    <UAlert
      v-if="error"
      class="mt-5"
      color="error"
      variant="soft"
      :title="t('reports.unavailableTitle')"
      :actions="[{ label: t('reports.tryAgain'), onClick: () => refresh() }]"
    />

    <div
      v-if="pending && !(tab === 'attendance' ? data?.attendance : data?.leave)"
      class="people-card mt-5 p-5"
    >
      <USkeleton class="h-96" />
    </div>

    <ReportsAttendanceMatrix
      v-else-if="tab === 'attendance' && data?.attendance"
      :attendance="data.attendance"
      :days="days"
      :status-legend="STATUS_LEGEND"
      :status-class="statusClass"
      :employee-tooltip="employeeTooltip"
      :day-tooltip="dayTooltip"
      :summary-tooltip="summaryTooltip"
    />

    <ReportsLeaveSummary
      v-else-if="tab === 'leave' && data?.leave"
      :leave="data.leave"
      :year="year"
      :chart-option="leaveChartOption"
      :chart-theme="chartTheme"
    />

    <ListPagination
      v-if="tab === 'attendance' ? data?.attendance : data?.leave"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="(data?.attendance || data?.leave)?.total || 0"
      :total-pages="(data?.attendance || data?.leave)?.total_pages"
      :loading="pending"
      :label="t('reports.employeesLabel')"
    />
  </div>
</template>

<style scoped>
.people-matrix-scroll {
  width: 100%;
  max-width: 100%;
  max-block-size: min(68dvh, 640px);
  overflow: auto;
  isolation: isolate;
  overscroll-behavior: contain;
}

.people-matrix-table {
  width: 100%;
  min-width: max-content;
  border-collapse: separate;
  border-spacing: 0;
}

.people-matrix-table :is(th, td) {
  white-space: nowrap;
  overflow-wrap: normal;
}

.people-matrix-day {
  width: 2.5rem;
  min-width: 2.5rem;
}

.people-matrix-table thead th.people-matrix-day {
  position: sticky;
  inset-block-start: 0;
  z-index: 20;
  background: var(--people-canvas);
}

.people-sticky-left {
  position: sticky;
  inset-inline-start: 0;
  z-index: 15;
  width: 13rem;
  min-width: 13rem;
  max-width: 13rem;
  background: var(--people-surface);
  box-shadow: 6px 0 12px -8px rgb(15 23 42 / 0.16);
}

.people-sticky-right {
  position: sticky;
  inset-inline-end: 0;
  z-index: 15;
  width: 11rem;
  min-width: 11rem;
  max-width: 11rem;
  background: var(--people-surface);
  box-shadow: -6px 0 12px -8px rgb(15 23 42 / 0.16);
}

.people-matrix-table thead th.people-sticky-left,
.people-matrix-table thead th.people-sticky-right {
  position: sticky;
  inset-block-start: 0;
  z-index: 30;
  background: var(--people-surface);
}

.people-sticky-left-inner {
  min-width: 0;
  max-width: 11rem;
}

.people-matrix-table tbody tr.group:hover th.people-sticky-left,
.people-matrix-table tbody tr.group:hover td.people-sticky-right {
  background: var(--people-canvas);
}

.people-day-pill {
  min-width: 2rem;
  height: 1.5rem;
  white-space: nowrap;
}

.people-mobile-pill {
  min-width: 1.75rem;
  height: 1.25rem;
  white-space: nowrap;
}

.people-leave-emp {
  max-width: 15rem;
}

.people-leave-type {
  max-width: 12rem;
}
</style>
