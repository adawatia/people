<script setup lang="ts">
import type { AttendanceMatrix, AttendanceReportRow, LeaveSummary } from '#shared/types/report'

const { t } = useI18n()
useSeoMeta({ title: () => t('reports.title') })

const chartTheme = useChartTheme()
const api = useHrmsApi()
const list = useListState({ unit_id: '0', department_id: '0', sort_order: 'asc' }, '', { preserve: ['tab'] })
const auth = useAuth()
const workspace = useWorkspace()
const canChooseScope = computed(() => auth.scopeType.value === 'ORGANIZATION')
const unit = list.field('unit_id')
const department = list.field('department_id')
const unitId = computed({
  get: () => Number(unit.value) || 0,
  set: (value) => { void list.update({ unit_id: value, department_id: 0 }) }
})
const departmentId = computed({
  get: () => Number(department.value) || 0,
  set: (value) => { department.value = String(value) }
})
const scopeQuery = computed(() => canChooseScope.value
  ? { unit_id: unitId.value || undefined, department_id: departmentId.value || undefined }
  : {})

const canAttendanceReport = computed(() => auth.hasPermission('reports.attendance'))
const canLeaveReport = computed(() => auth.hasPermission('reports.leave'))
const reportTab = list.field('tab')
const tab = computed(() => {
  if (reportTab.value === 'leave' && canLeaveReport.value) return 'leave'
  return canAttendanceReport.value ? 'attendance' : 'leave'
})
const defaultMonth = localDateKey().slice(0, 7)
const defaultYear = String(new Date().getFullYear())
const month = list.field('month', defaultMonth)
const yearField = list.field('year', defaultYear)
const year = computed({
  get: () => Number(yearField.value) || new Date().getFullYear(),
  set: (value) => {
    const parsed = Number(value)
    if (Number.isInteger(parsed) && parsed >= 2000 && parsed <= 2100) {
      void list.update({ year: parsed })
    }
  }
})

const dataKey = computed(() => `reports:${auth.user.value?.id ?? 'guest'}:${workspace.current.value}:${tab.value}`)
const { data: rawData, pending, error, refresh } = await useLazyAsyncData(dataKey, async (_app, { signal }) => {
  if (tab.value === 'attendance') {
    if (!canAttendanceReport.value) return { attendance: null, leave: null }
    const validMonth = /^\d{4}-\d{2}$/.test(month.value) ? month.value : defaultMonth
    const [yearValue, monthValue] = validMonth.split('-').map(Number)
    return {
      attendance: await api.request<AttendanceMatrix>('reports/attendance-matrix', {
        signal,
        query: { ...list.query.value, ...scopeQuery.value, year: yearValue, month: monthValue }
      }),
      leave: null
    }
  }
  if (!canLeaveReport.value) return { attendance: null, leave: null }
  return {
    attendance: null,
    leave: await api.request<LeaveSummary>('reports/leave-summary', {
      signal,
      query: { ...list.query.value, ...scopeQuery.value, year: year.value }
    })
  }
}, { watch: [tab, month, year, list.query, scopeQuery] })

const data = useRetainedData(rawData)
const currentReport = computed(() => tab.value === 'attendance' ? data.value?.attendance : data.value?.leave)
const activeCount = computed(() => Number(Boolean(list.search.value.trim() || list.query.value.search))
  + Number(tab.value === 'attendance' ? month.value !== defaultMonth : year.value !== Number(defaultYear))
  + (canChooseScope.value ? Number(Boolean(unitId.value)) + Number(Boolean(departmentId.value)) : 0))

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
      <ListDateEntry
        v-if="tab === 'attendance'"
        v-model="month"
        :label="t('reports.fields.month')"
        precision="month"
        min="2000-01"
        max="2100-12"
        required
      />
      <ListDateEntry
        v-else
        :model-value="String(year)"
        :label="t('reports.fields.year')"
        precision="year"
        min="2000"
        max="2100"
        required
        @update:model-value="year = Number($event)"
      />
    </div>

    <PageCategoryTabs
      :active="tab"
      label="Report category"
    >
      <button
        v-if="auth.hasPermission('reports.attendance')"
        type="button"
        class="flex items-center gap-2"
        :aria-pressed="tab === 'attendance'"
        @click="reportTab = 'attendance'"
      >
        <UIcon
          name="i-lucide-calendar-days"
          aria-hidden="true"
        />{{ t('reports.tabs.attendance') }}
      </button>
      <button
        v-if="auth.hasPermission('reports.leave')"
        type="button"
        class="flex items-center gap-2"
        :aria-pressed="tab === 'leave'"
        @click="reportTab = 'leave'"
      >
        <UIcon
          name="i-lucide-clipboard-list"
          aria-hidden="true"
        />{{ t('reports.tabs.leave') }}
      </button>
    </PageCategoryTabs>

    <ListControls
      v-model:search="list.search.value"
      :active="activeCount > 0"
      :active-count="activeCount"
      :search-placeholder="t('reports.searchPlaceholder')"
      :search-placeholder-mobile="t('reports.searchMobile')"
      @clear="list.clear"
    >
      <template
        v-if="canChooseScope"
        #default
      >
        <UFormField label="Unit">
          <RemoteSelect
            v-model="unitId"
            endpoint="org/units"
            label="All units"
            clearable
          />
        </UFormField>
        <UFormField label="Department">
          <RemoteSelect
            v-model="departmentId"
            endpoint="org/departments"
            label="All departments"
            clearable
            :filters="{ unit_id: unitId || undefined }"
          />
        </UFormField>
      </template>
    </ListControls>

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
      class="people-card workforce-panel mt-5 p-5"
    >
      <USkeleton class="h-96" />
    </div>

    <ListEmptyState
      v-else-if="!pending && !error && currentReport && !currentReport.items.length"
      :title="t('reports.noResults')"
      :filtered="activeCount > 0"
      @reset="list.clear"
    />

    <section
      v-else-if="tab === 'attendance' && data?.attendance"
      class="people-card workforce-panel mt-5 overflow-hidden border border-[var(--people-border)]"
      :class="{ 'people-refetching': pending }"
    >
      <!-- Status Legend + Scroll Guidance Bar -->
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--people-border)] bg-[var(--people-surface)] px-4 py-2.5">
        <div class="flex flex-wrap items-center gap-1.5">
          <UTooltip
            v-for="code in STATUS_LEGEND"
            :key="code"
            :text="t(`reports.statuses.${code}`)"
          >
            <span class="inline-flex items-center gap-1.5 rounded-md border border-[var(--people-border)] bg-[var(--people-canvas)] px-2 py-0.5 text-[11px]">
              <span
                class="inline-flex h-4 min-w-5 items-center justify-center rounded px-1 font-semibold leading-none"
                :class="statusClass(code)"
              >{{ code }}</span>
              <span class="hidden text-muted sm:inline">{{ t(`reports.statuses.${code}`) }}</span>
            </span>
          </UTooltip>
        </div>
        <span class="hidden items-center gap-1 text-[11px] text-muted md:inline-flex">
          <UIcon
            name="i-lucide-pin"
            class="size-3.5 text-primary"
          />
          <span>{{ t('reports.scrollHint') }}</span>
        </span>
      </div>

      <!-- Desktop & Tablet Matrix with Sticky Left Employee + Sticky Right P/A/HD/L Summary -->
      <div
        class="people-matrix-scroll hidden md:block"
        role="region"
        :aria-label="t('reports.matrixRegionLabel')"
        aria-describedby="attendance-matrix-caption"
        tabindex="0"
      >
        <table class="people-matrix-table text-center text-xs">
          <caption
            id="attendance-matrix-caption"
            class="sr-only"
          >
            {{ t('reports.matrixCaption') }}
          </caption>
          <thead>
            <tr>
              <th
                scope="col"
                class="people-sticky-left border-b border-r border-[var(--people-border)] px-4 py-2.5 text-left text-xs font-semibold"
              >
                {{ t('reports.columns.employee') }}
              </th>
              <th
                v-for="day in days"
                :key="day"
                scope="col"
                class="people-matrix-day border-b border-[var(--people-border)] px-1 py-2.5 text-center font-semibold text-muted tabular-nums"
              >
                {{ day }}
              </th>
              <th
                scope="col"
                class="people-sticky-right border-b border-l border-[var(--people-border)] px-2 py-2 text-center"
              >
                <div class="grid grid-cols-4 gap-1 text-[11px] font-semibold">
                  <UTooltip :text="t('reports.statuses.P')">
                    <span class="rounded bg-[var(--people-mint)]/60 py-0.5 text-[var(--people-mint-ink)]">
                      {{ t('reports.columns.presentShort') }}
                    </span>
                  </UTooltip>
                  <UTooltip :text="t('reports.statuses.A')">
                    <span class="rounded bg-[var(--people-rose)]/60 py-0.5 text-[var(--people-rose-ink)]">
                      {{ t('reports.columns.absentShort') }}
                    </span>
                  </UTooltip>
                  <UTooltip :text="t('reports.statuses.HD')">
                    <span class="rounded bg-[var(--people-yellow)]/60 py-0.5 text-[var(--people-yellow-ink)]">
                      {{ t('reports.columns.halfDayShort') }}
                    </span>
                  </UTooltip>
                  <UTooltip :text="t('reports.statuses.L')">
                    <span class="rounded bg-[var(--people-lavender)]/60 py-0.5 text-[var(--people-lavender-ink)]">
                      {{ t('reports.columns.leaveShort') }}
                    </span>
                  </UTooltip>
                </div>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in data?.attendance?.items"
              :key="row.employee_id"
              class="group"
            >
              <th
                scope="row"
                class="people-sticky-left border-b border-r border-[var(--people-border)] px-4 py-2 text-left font-normal transition-colors group-hover:bg-[var(--people-canvas)]"
              >
                <UTooltip :text="employeeTooltip(row)">
                  <div class="people-sticky-left-inner">
                    <p class="truncate font-semibold text-[var(--people-text)]">
                      {{ row.employee_name }}
                    </p>
                    <p class="mt-0.5 truncate text-[11px] text-muted">
                      {{ row.employee_code }} · {{ row.department_name || '—' }}
                    </p>
                  </div>
                </UTooltip>
              </th>
              <td
                v-for="day in days"
                :key="day"
                class="people-matrix-day border-b border-[var(--people-border)] px-1 py-1.5 text-center transition-colors group-hover:bg-[var(--people-canvas)]"
              >
                <UTooltip :text="dayTooltip(day, row.day_status_map[day])">
                  <span
                    class="people-day-pill inline-flex items-center justify-center rounded-md px-1 text-[11px] font-semibold leading-none"
                    :class="statusClass(row.day_status_map[day])"
                  >{{ row.day_status_map[day] || '·' }}</span>
                </UTooltip>
              </td>
              <td class="people-sticky-right border-b border-l border-[var(--people-border)] px-2 py-2 transition-colors group-hover:bg-[var(--people-canvas)]">
                <UTooltip :text="summaryTooltip(row)">
                  <div class="grid grid-cols-4 gap-1 text-center text-xs font-semibold tabular-nums">
                    <span
                      class="rounded py-0.5"
                      :class="row.total_present > 0 ? 'bg-[var(--people-mint)]/55 text-[var(--people-mint-ink)]' : 'text-muted'"
                    >{{ row.total_present }}</span>
                    <span
                      class="rounded py-0.5"
                      :class="row.total_absent > 0 ? 'bg-[var(--people-rose)]/55 text-[var(--people-rose-ink)]' : 'text-muted'"
                    >{{ row.total_absent }}</span>
                    <span
                      class="rounded py-0.5"
                      :class="row.total_half_day > 0 ? 'bg-[var(--people-yellow)]/55 text-[var(--people-yellow-ink)]' : 'text-muted'"
                    >{{ row.total_half_day }}</span>
                    <span
                      class="rounded py-0.5"
                      :class="row.total_leave > 0 ? 'bg-[var(--people-lavender)]/55 text-[var(--people-lavender-ink)]' : 'text-muted'"
                    >{{ row.total_leave }}</span>
                  </div>
                </UTooltip>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Mobile Compact Cards with Always-Visible P/A/HD/L Summary + Horizontal Day Strip -->
      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="row in data?.attendance?.items"
          :key="row.employee_id"
          class="space-y-3 p-4 mobile-record"
        >
          <div class="mobile-record-heading flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-semibold">
                {{ row.employee_name }}
              </p>
              <p class="mt-0.5 truncate text-xs text-muted">
                {{ row.employee_code }} · {{ row.department_name || '—' }}
              </p>
            </div>
            <div class="grid shrink-0 grid-cols-4 gap-1 text-center text-[11px] font-semibold tabular-nums">
              <span class="rounded bg-[var(--people-mint)]/70 px-1.5 py-0.5 text-[var(--people-mint-ink)]">
                {{ t('reports.columns.presentShort') }} {{ row.total_present }}
              </span>
              <span class="rounded bg-[var(--people-rose)]/70 px-1.5 py-0.5 text-[var(--people-rose-ink)]">
                {{ t('reports.columns.absentShort') }} {{ row.total_absent }}
              </span>
              <span class="rounded bg-[var(--people-yellow)]/70 px-1.5 py-0.5 text-[var(--people-yellow-ink)]">
                {{ t('reports.columns.halfDayShort') }} {{ row.total_half_day }}
              </span>
              <span class="rounded bg-[var(--people-lavender)]/70 px-1.5 py-0.5 text-[var(--people-lavender-ink)]">
                {{ t('reports.columns.leaveShort') }} {{ row.total_leave }}
              </span>
            </div>
          </div>

          <div
            class="flex gap-1.5 overflow-x-auto pb-1"
            role="region"
            :aria-label="row.employee_name"
            tabindex="0"
          >
            <div
              v-for="day in days"
              :key="day"
              class="flex shrink-0 flex-col items-center gap-1 rounded-lg border border-[var(--people-border)] bg-[var(--people-canvas)] px-1.5 py-1"
            >
              <span class="text-[10px] font-medium text-muted tabular-nums">{{ day }}</span>
              <span
                class="people-mobile-pill inline-flex items-center justify-center rounded px-1 text-[10px] font-semibold leading-none"
                :class="statusClass(row.day_status_map[day])"
              >{{ row.day_status_map[day] || '·' }}</span>
            </div>
          </div>
        </article>
      </div>
    </section>

    <section
      v-else-if="tab === 'leave' && data?.leave"
      class="people-card workforce-panel mt-5 overflow-hidden border border-[var(--people-border)]"
    >
      <div class="border-b border-[var(--people-border)] p-5 sm:px-6">
        <h3 class="font-semibold">
          {{ t('reports.leaveChartTitle') }}
        </h3>
        <p class="mt-1 text-sm text-muted">
          {{ t('reports.leaveChartSubtitle', { year }) }}
        </p>
        <ClientOnly>
          <VChart
            :theme="chartTheme"
            class="mt-4 h-72 w-full"
            :option="leaveChartOption"
            autoresize
            :aria-label="t('reports.leaveChartLabel')"
          />
          <template #fallback>
            <USkeleton class="mt-4 h-72 w-full" />
          </template>
        </ClientOnly>
      </div>

      <div class="hidden overflow-x-auto md:block">
        <table class="w-full min-w-[720px] text-left text-sm">
          <thead class="bg-muted/5 text-xs text-muted">
            <tr>
              <th class="px-6 py-3">
                {{ t('reports.columns.employee') }}
              </th>
              <th class="px-4 py-3">
                {{ t('reports.columns.leaveType') }}
              </th>
              <th class="px-4 py-3 text-right">
                {{ t('reports.columns.allocated') }}
              </th>
              <th class="px-4 py-3 text-right">
                {{ t('reports.columns.used') }}
              </th>
              <th class="px-4 py-3 text-right">
                {{ t('reports.columns.pending') }}
              </th>
              <th class="px-6 py-3 text-right">
                {{ t('reports.columns.available') }}
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--people-border)]">
            <tr
              v-for="row in data?.leave?.items"
              :key="`${row.employee_id}-${row.leave_type_code}`"
            >
              <td class="people-leave-emp px-6 py-3">
                <UTooltip :text="`${row.employee_name} (${row.employee_code})`">
                  <div class="min-w-0">
                    <p class="truncate font-semibold">
                      {{ row.employee_name }}
                    </p>
                    <p class="truncate text-xs text-muted">
                      {{ row.employee_code }}
                    </p>
                  </div>
                </UTooltip>
              </td>
              <td class="people-leave-type px-4 py-3">
                <UTooltip :text="row.leave_type_name">
                  <span class="block truncate">{{ row.leave_type_name }}</span>
                </UTooltip>
              </td>
              <td class="px-4 py-3 text-right tabular-nums">
                {{ row.allocated }}
              </td>
              <td class="px-4 py-3 text-right tabular-nums">
                {{ row.used }}
              </td>
              <td class="px-4 py-3 text-right tabular-nums">
                {{ row.pending }}
              </td>
              <td class="px-6 py-3 text-right font-semibold tabular-nums">
                {{ row.available }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="row in data?.leave?.items"
          :key="`${row.employee_id}-${row.leave_type_code}`"
          class="p-4 mobile-record"
        >
          <div class="mobile-record-heading flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <p class="truncate font-semibold">
                {{ row.employee_name }}
              </p>
              <p class="mt-0.5 truncate text-xs text-muted">
                {{ row.employee_code }} · {{ row.leave_type_name }}
              </p>
            </div>
            <p class="shrink-0 text-xl font-semibold tabular-nums">
              {{ row.available }}
            </p>
          </div>
          <div class="mt-3 grid grid-cols-3 gap-2 text-xs text-muted tabular-nums">
            <span>{{ row.allocated }} {{ t('reports.columns.allocated') }}</span>
            <span>{{ row.used }} {{ t('reports.columns.used') }}</span>
            <span>{{ row.pending }} {{ t('reports.columns.pending') }}</span>
          </div>
        </article>
      </div>
    </section>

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
