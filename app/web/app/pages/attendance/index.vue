<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { AttendanceCorrection, AttendanceRecord, AttendanceSummary } from '#shared/types/attendance'

const chartTheme = useChartTheme()

const { t, locale } = useI18n()
useSeoMeta({ title: () => t('attendance.title') })
const auth = useAuth()
const workspace = useWorkspace()
const api = useHrmsApi()
const list = useListState({ sort_order: 'desc' })
const correctionList = useListState({}, 'correction_')
const toast = useToast()
const employeeId = computed(() => auth.user.value?.employee_id)
const personalView = computed(() => workspace.current.value === 'MY')
const monthCursor = ref(new Date(new Date().getFullYear(), new Date().getMonth(), 1))
const monthChanged = computed(() => monthCursor.value.getFullYear() !== new Date().getFullYear() || monthCursor.value.getMonth() !== new Date().getMonth())
function resetAttendanceFilters() {
  list.clear()
  correctionList.clear()
  monthCursor.value = new Date(new Date().getFullYear(), new Date().getMonth(), 1)
}
const correctionRecord = ref<AttendanceRecord | null>(null)
const correction = reactive({ requested_punch_in: '', requested_punch_out: '', reason: '' })
const correctionLoading = ref(false)
// Correction requests require this capability and the caller's row scope.
const canRequestCorrection = computed(() => auth.hasPermission('attendance.correct'))

function dateKey(value: Date) {
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

watch(monthCursor, () => {
  list.page.value = 1
})
const intlLocale = computed(() => locale.value === 'hi' ? 'hi-IN' : 'en-IN')
const monthKey = computed(() => `${monthCursor.value.getFullYear()}-${monthCursor.value.getMonth() + 1}`)
const monthLabel = computed(() => new Intl.DateTimeFormat(intlLocale.value, { month: 'long', year: 'numeric' }).format(monthCursor.value))

const { data: rawAttendanceData, pending, error, refresh } = await useAsyncData(
  'my-attendance',
  async () => {
    if (!personalView.value || !employeeId.value) return null
    const year = monthCursor.value.getFullYear()
    const month = monthCursor.value.getMonth() + 1
    const first = new Date(year, month - 1, 1)
    const last = new Date(year, month, 0)
    const [records, summary, corrections] = await Promise.all([
      api.request<AttendanceRecord[]>(`attendance/employee/${employeeId.value}/calendar`, { query: { year, month } }),
      api.request<AttendanceSummary>(`attendance/employee/${employeeId.value}/summary`, { query: { year, month } }),
      api.request<PaginatedResponse<AttendanceCorrection>>('attendance/corrections', { query: correctionList.query.value })
    ])
    return { records, summary, corrections, first: dateKey(first), last: dateKey(last) }
  },
  { watch: [monthKey, employeeId, personalView, correctionList.query] }
)
const attendanceData = useRetainedData(rawAttendanceData)
const { data: rawScopedRecords, pending: scopedPending, error: scopedError, refresh: refreshScoped } = await useAsyncData(
  'scoped-attendance',
  async () => {
    if (personalView.value) return null
    const year = monthCursor.value.getFullYear()
    const month = monthCursor.value.getMonth() + 1
    return await api.request<PaginatedResponse<AttendanceRecord>>('attendance/', {
      query: {
        from_date: `${year}-${String(month).padStart(2, '0')}-01`,
        to_date: dateKey(new Date(year, month, 0)),
        ...list.query.value
      }
    })
  },
  { watch: [monthKey, personalView, list.query] }
)
const scopedRecords = useRetainedData(rawScopedRecords)

const records = computed(() => attendanceData.value?.records || [])
const recordMap = computed(() => new Map(records.value.map(record => [record.attendance_date, record])))
const selectedMobileDate = ref(dateKey(new Date()))
watch(monthCursor, (next) => {
  const today = new Date()
  if (next.getFullYear() === today.getFullYear() && next.getMonth() === today.getMonth()) {
    selectedMobileDate.value = dateKey(today)
  } else {
    selectedMobileDate.value = dateKey(new Date(next.getFullYear(), next.getMonth(), 1))
  }
})
const calendarDays = computed(() => {
  const year = monthCursor.value.getFullYear()
  const month = monthCursor.value.getMonth()
  const firstDay = new Date(year, month, 1)
  const offset = (firstDay.getDay() + 6) % 7
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const days: Array<{ date: Date, key: string, currentMonth: boolean, record?: AttendanceRecord }> = []
  for (let index = -offset; index < daysInMonth + (7 - ((offset + daysInMonth) % 7 || 7)); index++) {
    const date = new Date(year, month, index + 1)
    const key = dateKey(date)
    days.push({ date, key, currentMonth: date.getMonth() === month, record: recordMap.value.get(key) })
  }
  return days
})
const selectedMobileDay = computed(() =>
  calendarDays.value.find(day => day.key === selectedMobileDate.value)
  || calendarDays.value.find(day => day.currentMonth)
  || calendarDays.value[0]
)

function statusDotClass(status?: string) {
  switch (status) {
    case 'PRESENT':
      return 'bg-emerald-500'
    case 'ABSENT':
      return 'bg-rose-500'
    case 'ON_LEAVE':
      return 'bg-primary'
    case 'HALF_DAY':
    case 'MISSED_PUNCH':
      return 'bg-amber-500'
    case 'HOLIDAY':
      return 'bg-sky-500'
    case 'WEEKLY_OFF':
      return 'bg-slate-400'
    default:
      return 'bg-muted/40'
  }
}

const summaryCards = computed(() => {
  const summary = attendanceData.value?.summary
  return [
    { label: t('nav.attendance'), value: `${summary?.attendance_percentage ?? 0}%`, note: t('attendance.daysPresentNote', { count: summary?.total_present ?? 0 }), icon: 'i-lucide-gauge', tone: 'var(--people-mint)' },
    { label: t('attendance.workingDays'), value: summary?.total_working_days ?? 0, note: t('attendance.halfDaysNote', { count: summary?.total_half_day ?? 0 }), icon: 'i-lucide-calendar-range', tone: 'var(--people-blue)' },
    { label: t('attendance.lateArrivals'), value: summary?.total_late ?? 0, note: t('attendance.earlyExitsNote', { count: summary?.total_early_exit ?? 0 }), icon: 'i-lucide-clock-alert', tone: 'var(--people-peach)' },
    { label: t('nav.overtime'), value: formatDuration(summary?.total_overtime_minutes ?? 0), note: t('attendance.missedPunchesNote', { count: summary?.total_missed_punch ?? 0 }), icon: 'i-lucide-timer-reset', tone: 'var(--people-forest)' }
  ]
})

const statusSegments = computed(() => {
  const summary = attendanceData.value?.summary
  return [
    { label: t('status.PRESENT'), value: summary?.total_present ?? 0, color: chartTheme.value ? '#8ad5a4' : '#1d613a' },
    { label: t('status.HALF_DAY'), value: summary?.total_half_day ?? 0, color: chartTheme.value ? '#fdba74' : '#9a4f0a' },
    { label: t('status.ON_LEAVE'), value: summary?.total_leave ?? 0, color: chartTheme.value ? '#b4e6c3' : '#287448' },
    { label: t('status.ABSENT'), value: summary?.total_absent ?? 0, color: chartTheme.value ? '#fda4af' : '#b42336' },
    { label: t('status.MISSED_PUNCH'), value: summary?.total_missed_punch ?? 0, color: chartTheme.value ? '#fcd34d' : '#925d07' },
    { label: t('status.WEEKLY_OFF'), value: summary?.total_weekly_off ?? 0, color: chartTheme.value ? '#afc0b3' : '#617168' },
    { label: t('attendance.publicHoliday'), value: summary?.total_holiday ?? 0, color: chartTheme.value ? '#9bc9da' : '#336b83' }
  ].filter(segment => segment.value > 0)
})

const chartTotal = computed(() => statusSegments.value.reduce((total, segment) => total + segment.value, 0))
const attendanceChartOption = computed<ECOption>(() => ({
  animation: false,
  backgroundColor: 'transparent',
  tooltip: {
    trigger: 'item',
    confine: true,
    valueFormatter: value => `${value} ${t('reports.daysUnit')}`
  },
  title: {
    text: `${chartTotal.value}`,
    subtext: t('attendance.recordedDays'),
    left: 'center',
    top: 'center',
    textStyle: { fontSize: 22, fontWeight: 700, color: chartTheme.value ? '#edf5ee' : '#1b2820' },
    subtextStyle: { fontSize: 11, color: chartTheme.value ? '#afc0b3' : '#617168' }
  },
  series: [{
    name: t('attendance.statusSeries'),
    type: 'pie',
    radius: ['58%', '78%'],
    center: ['50%', '50%'],
    avoidLabelOverlap: true,
    label: { show: false },
    labelLine: { show: false },
    data: statusSegments.value.map(segment => ({
      name: segment.label,
      value: segment.value,
      itemStyle: { color: segment.color }
    }))
  }]
}))

function formatDuration(minutes: number) {
  if (!minutes) return `0${t('dashboard.hoursShort')}`
  const hours = Math.floor(minutes / 60)
  const remainder = minutes % 60
  return remainder ? `${hours}${t('dashboard.hoursShort')} ${remainder}${t('overtime.minutesShort')}` : `${hours}${t('dashboard.hoursShort')}`
}

function formatTime(value?: string | null) {
  if (!value) return '—'
  const timePart = value.includes('T') ? (value.split('T')[1] || '') : value
  const [hours, minutes] = timePart.split(':')
  const h = Number(hours)
  const m = Number(minutes)
  if (Number.isNaN(h) || Number.isNaN(m)) return '—'
  const date = new Date(2000, 0, 1, h, m)
  return new Intl.DateTimeFormat(intlLocale.value, { hour: '2-digit', minute: '2-digit' }).format(date)
}

function moveMonth(delta: number) {
  monthCursor.value = new Date(monthCursor.value.getFullYear(), monthCursor.value.getMonth() + delta, 1)
}

function openCorrection(record: AttendanceRecord) {
  correctionRecord.value = record
  correction.requested_punch_in = record.punch_in?.slice(0, 5) || ''
  correction.requested_punch_out = record.punch_out?.slice(0, 5) || ''
  correction.reason = ''
}

async function submitCorrection() {
  if (correctionLoading.value) return
  if (!correctionRecord.value || correction.reason.trim().length < 5) return
  correctionLoading.value = true
  try {
    await api.request<AttendanceCorrection>('attendance/corrections', {
      method: 'POST',
      body: {
        attendance_record_id: correctionRecord.value.id,
        requested_punch_in: correction.requested_punch_in || null,
        requested_punch_out: correction.requested_punch_out || null,
        reason: correction.reason.trim()
      }
    })
    toast.add({ title: t('attendance.toasts.correctionSubmitted'), description: t('attendance.toasts.correctionSubmittedDesc'), color: 'success', icon: 'i-lucide-circle-check' })
    correctionRecord.value = null
    await Promise.all([refresh(), refreshScoped()])
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string } }
    toast.add({ title: t('attendance.toasts.correctionError'), description: candidate.data?.statusMessage || t('attendance.toasts.correctionErrorDesc'), color: 'error' })
  } finally {
    correctionLoading.value = false
  }
}

function hasPendingCorrection(recordId: number) {
  return records.value.find(item => item.id === recordId)?.has_pending_correction || false
}
</script>

<template>
  <div class="people-page">
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(attendanceData)"
    />
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ t('attendance.title') }}
        </h1>
        <p class="mt-2 max-w-2xl text-sm leading-6 text-muted">
          {{ personalView ? t('attendance.selfSubtitle') : t('attendance.scopedSubtitle') }}
        </p>
      </div>
      <div class="flex items-center gap-2">
        <UButton
          icon="i-lucide-chevron-left"
          color="neutral"
          variant="soft"
          :aria-label="t('attendance.previousMonth')"
          @click="moveMonth(-1)"
        />
        <span class="min-w-36 text-center text-sm font-semibold">{{ monthLabel }}</span>
        <UButton
          icon="i-lucide-chevron-right"
          color="neutral"
          variant="soft"
          :aria-label="t('attendance.nextMonth')"
          @click="moveMonth(1)"
        />
      </div>
    </div>
    <UButton
      v-if="personalView && monthChanged"
      class="mt-4"
      variant="outline"
      color="neutral"
      icon="i-lucide-rotate-ccw"
      @click="resetAttendanceFilters"
    >
      {{ t('common.resetFilters') }}
    </UButton>

    <ListControls
      v-if="!personalView"
      v-model:search="list.search.value"
      v-model:sort-by="list.sortBy.value"
      v-model:sort-order="list.sortOrder.value"
      :active="list.active.value || monthChanged"
      :sorts="[{ label: t('owner.cols.date'), value: 'attendance_date' }, { label: t('common.status'), value: 'status' }]"
      :search-placeholder="t('reports.searchPlaceholder')"
      @clear="resetAttendanceFilters"
    >
      <template #quick>
        <UButton
          v-for="option in ['ALL', 'PRESENT', 'ABSENT', 'ON_LEAVE', 'HALF_DAY']"
          :key="option"
          size="sm"
          :variant="list.field('status', 'ALL').value === option ? 'soft' : 'ghost'"
          :color="list.field('status', 'ALL').value === option ? 'primary' : 'neutral'"
          :aria-pressed="list.field('status', 'ALL').value === option"
          @click="list.field('status', 'ALL').value = option"
        >
          {{ option === 'ALL' ? t('common.allStatuses') : t(`status.${option}`) }}
        </UButton>
      </template>
    </ListControls>

    <UAlert
      v-if="personalView && auth.user.value?.is_superuser"
      class="mt-6"
      color="info"
      variant="soft"
      icon="i-lucide-shield-check"
      :title="t('settings.techAccountTitle')"
      :description="t('attendance.techAccountDesc')"
    />
    <UAlert
      v-else-if="personalView && !employeeId"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-user-round-x"
      :title="t('common.noLinkedEmployeeTitle')"
      :description="t('attendance.noLinkedEmployeeDesc')"
    />
    <UAlert
      v-else-if="personalView && error"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('common.updatesLoadErrorTitle')"
      :description="t('attendance.loadErrorDesc')"
      :actions="[{ label: t('attendance.refreshAttendance'), onClick: () => refresh() }]"
    />

    <section
      v-if="!personalView"
      class="people-card mt-7 overflow-hidden"
    >
      <div
        v-if="scopedPending && !scopedRecords"
        class="space-y-3 p-5"
      >
        <USkeleton
          v-for="index in 6"
          :key="index"
          class="h-14 w-full"
        />
      </div>
      <UAlert
        v-else-if="scopedError"
        class="m-5"
        color="warning"
        variant="soft"
        :title="t('attendance.scopedLoadErrorTitle')"
        :description="t('attendance.scopedLoadErrorDesc')"
        :actions="[{ label: t('common.refresh'), onClick: () => refreshScoped() }]"
      />
      <div
        v-else-if="scopedRecords?.items.length"
        class="overflow-x-auto"
      >
        <div
          class="hidden overflow-x-auto md:block"
          tabindex="0"
          :aria-label="t('attendance.recordsTableAria')"
        >
          <table class="w-full min-w-[680px] text-left text-sm">
            <thead class="bg-muted/5 text-xs uppercase tracking-wide text-muted">
              <tr>
                <th class="px-5 py-3">
                  {{ t('attendance.employeeIdCol') }}
                </th><th class="px-4 py-3">
                  {{ t('owner.cols.date') }}
                </th><th class="px-4 py-3">
                  {{ t('common.status') }}
                </th><th class="px-4 py-3">
                  {{ t('attendance.workedCol') }}
                </th><th class="px-4 py-3">
                  {{ t('nav.overtime') }}
                </th><th class="px-5 py-3">
                  {{ t('owner.cols.exceptions') }}
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[var(--people-border)]">
              <tr
                v-for="record in scopedRecords?.items"
                :key="record.id"
              >
                <td class="px-5 py-4 font-semibold">
                  #{{ record.employee_id }}
                </td>
                <td class="px-4 py-4">
                  {{ record.attendance_date }}
                </td>
                <td class="px-4 py-4">
                  <AttendanceStatusBadge :status="record.status" />
                </td>
                <td class="px-4 py-4">
                  {{ formatDuration(record.worked_minutes) }}
                </td>
                <td class="px-4 py-4">
                  {{ formatDuration(record.overtime_minutes) }}
                </td>
                <td class="px-5 py-4 text-muted">
                  {{ [record.late_minutes ? `${record.late_minutes}${t('overtime.minutesShort')} ${t('attendance.late')}` : '', record.early_exit_minutes ? `${record.early_exit_minutes}${t('overtime.minutesShort')} ${t('attendance.earlyExit')}` : ''].filter(Boolean).join(' · ') || '—' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <article
            v-for="record in scopedRecords?.items"
            :key="record.id"
            class="p-5"
          >
            <div class="flex items-start justify-between gap-3">
              <h3 class="font-semibold">
                {{ t('common.employeeFallback', { id: record.employee_id }) }}
              </h3><AttendanceStatusBadge :status="record.status" />
            </div>
            <dl class="mt-4 grid grid-cols-2 gap-4 text-sm">
              <div>
                <dt class="text-xs text-muted">
                  {{ t('owner.cols.date') }}
                </dt><dd class="mt-1">
                  {{ record.attendance_date }}
                </dd>
              </div><div>
                <dt class="text-xs text-muted">
                  {{ t('attendance.workedCol') }}
                </dt><dd class="mt-1 tabular-nums">
                  {{ formatDuration(record.worked_minutes) }}
                </dd>
              </div><div>
                <dt class="text-xs text-muted">
                  {{ t('nav.overtime') }}
                </dt><dd class="mt-1 tabular-nums">
                  {{ formatDuration(record.overtime_minutes) }}
                </dd>
              </div><div>
                <dt class="text-xs text-muted">
                  {{ t('owner.cols.exceptions') }}
                </dt><dd class="mt-1">
                  {{ [record.late_minutes ? `${record.late_minutes}${t('overtime.minutesShort')} ${t('attendance.late')}` : '', record.early_exit_minutes ? `${record.early_exit_minutes}${t('overtime.minutesShort')} ${t('attendance.earlyExit')}` : ''].filter(Boolean).join(' · ') || '—' }}
                </dd>
              </div>
            </dl>
          </article>
        </div>
        <p class="border-t border-[var(--people-border)] px-5 py-3 text-xs text-muted">
          {{ t('attendance.scopedFooterNote', { month: monthLabel }) }}
        </p>
      </div>
      <div
        v-else
        class="p-10 text-center text-sm text-muted"
      >
        {{ t('attendance.scopedEmptyNote', { month: monthLabel }) }}
      </div>
    </section>

    <template v-if="personalView && employeeId">
      <div class="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <UCard class="order-2 lg:order-1">
          <template #header>
            <div>
              <h3 class="font-semibold">
                {{ t('attendance.breakdownTitle') }}
              </h3>
              <p class="mt-1 text-sm text-muted">
                {{ t('attendance.breakdownSubtitle', { month: monthLabel }) }}
              </p>
            </div>
          </template>
          <div class="flex flex-col items-center gap-6 sm:flex-row sm:flex-wrap sm:justify-center">
            <div class="w-full shrink-0 sm:w-56">
              <ClientOnly>
                <VChart
                  :theme="chartTheme"
                  class="block"
                  style="width: 100%; height: 14rem"
                  :option="attendanceChartOption"
                  :init-options="{ renderer: 'svg' }"
                  autoresize
                  :aria-label="t('attendance.breakdownAria')"
                />
                <template #fallback>
                  <USkeleton class="h-52 w-full" />
                </template>
              </ClientOnly>
            </div>
            <div class="grid w-full min-w-0 gap-3 sm:max-w-xs">
              <p class="text-sm text-muted">
                <span class="font-semibold tabular-nums text-default">{{ chartTotal }}</span> {{ t('attendance.recordedDays') }}
              </p>
              <div
                v-for="segment in statusSegments"
                :key="segment.label"
                class="flex items-center justify-between gap-4 text-sm"
              >
                <span class="flex items-center gap-2"><span
                  class="size-2.5 rounded-full"
                  :style="{ backgroundColor: segment.color }"
                />{{ segment.label }}</span>
                <span class="font-semibold tabular-nums">{{ segment.value }}</span>
              </div>
              <p class="pt-1 text-xs leading-5 text-muted">
                {{ t('attendance.nonWorkingNote') }}
              </p>
            </div>
          </div>
        </UCard>

        <DashboardSummary
          :label="t('attendance.summaryAria')"
          class="order-1 lg:order-2"
          variant="paired"
          :items="summaryCards"
          :pending="pending"
          :unavailable="!attendanceData"
        />
      </div>

      <section class="people-card mt-5 overflow-hidden">
        <div class="flex flex-col gap-2 border-b border-[var(--people-border)] px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div>
            <h3 class="font-semibold">
              {{ t('attendance.monthlyCalendar') }}
            </h3>
            <p class="mt-0.5 text-xs text-muted">
              {{ t('attendance.processedFor', { month: monthLabel }) }}
            </p>
          </div>
          <div class="flex flex-wrap gap-3 text-xs text-muted">
            <span class="flex items-center gap-1.5"><i class="size-2 rounded-full bg-emerald-500" />{{ t('attendance.legend.present') }}</span>
            <span class="flex items-center gap-1.5"><i class="size-2 rounded-full bg-rose-500" />{{ t('attendance.legend.absent') }}</span>
            <span class="flex items-center gap-1.5"><i class="size-2 rounded-full bg-primary" />{{ t('attendance.legend.leave') }}</span>
            <span class="flex items-center gap-1.5"><i class="size-2 rounded-full bg-amber-500" />{{ t('attendance.legend.attention') }}</span>
          </div>
        </div>

        <div class="hidden lg:block">
          <div class="grid grid-cols-7 border-b border-[var(--people-border)] bg-muted/5 text-center text-[11px] font-semibold uppercase tracking-wide text-muted">
            <div
              v-for="day in ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']"
              :key="day"
              class="px-2 py-2"
            >
              {{ t(`attendance.weekdays.${day}`) }}
            </div>
          </div>
          <div class="grid grid-cols-7">
            <div
              v-for="day in calendarDays"
              :key="day.key"
              class="min-h-20 border-b border-r border-[var(--people-border)] p-2 [&:nth-child(7n)]:border-r-0"
              :class="day.currentMonth ? '' : 'bg-muted/5 opacity-45'"
            >
              <div class="flex items-center justify-between gap-1">
                <span class="text-xs font-semibold tabular-nums">{{ day.date.getDate() }}</span>
                <span
                  v-if="day.key === dateKey(new Date())"
                  class="rounded-full bg-primary px-1.5 py-0.5 text-[10px] font-semibold text-white"
                >{{ t('attendance.today') }}</span>
              </div>
              <div
                v-if="day.record"
                class="mt-1.5 space-y-1"
              >
                <AttendanceStatusBadge :status="day.record.status" />
                <p class="text-[11px] font-medium text-muted tabular-nums">
                  {{ formatTime(day.record.punch_in) }} – {{ formatTime(day.record.punch_out) }}
                </p>
                <button
                  v-if="canRequestCorrection && ['MISSED_PUNCH', 'ABSENT'].includes(day.record.status) && !hasPendingCorrection(day.record.id)"
                  type="button"
                  class="block text-[11px] font-semibold text-primary hover:underline"
                  @click="openCorrection(day.record)"
                >
                  {{ t('attendance.requestCorrection') }}
                </button>
                <span
                  v-else-if="hasPendingCorrection(day.record.id)"
                  class="inline-flex text-[11px] font-medium text-amber-700 dark:text-amber-300"
                >{{ t('attendance.correctionPending') }}</span>
              </div>
            </div>
          </div>
        </div>

        <div class="lg:hidden">
          <div class="grid grid-cols-7 border-b border-[var(--people-border)] bg-muted/5 text-center text-[11px] font-semibold uppercase tracking-wide text-muted">
            <div
              v-for="day in ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']"
              :key="day"
              class="px-1 py-2"
            >
              {{ t(`attendance.weekdays.${day}`) }}
            </div>
          </div>
          <div class="grid grid-cols-7">
            <button
              v-for="day in calendarDays"
              :key="day.key"
              type="button"
              class="flex min-h-12 flex-col items-center justify-center gap-1 border-b border-r border-[var(--people-border)] p-1.5 text-center transition-colors [&:nth-child(7n)]:border-r-0"
              :class="[
                day.currentMonth ? '' : 'bg-muted/5 opacity-45',
                selectedMobileDay?.key === day.key ? 'bg-primary/10 ring-2 ring-inset ring-primary' : 'hover:bg-muted/5'
              ]"
              :aria-pressed="selectedMobileDay?.key === day.key"
              @click="selectedMobileDate = day.key"
            >
              <span
                class="grid size-6 place-items-center rounded-full text-xs font-semibold tabular-nums"
                :class="day.key === dateKey(new Date()) ? 'bg-primary text-white' : ''"
              >{{ day.date.getDate() }}</span>
              <span
                v-if="day.record"
                class="size-1.5 rounded-full"
                :class="statusDotClass(day.record.status)"
              />
              <span
                v-else
                class="size-1.5"
              />
            </button>
          </div>

          <div
            v-if="selectedMobileDay"
            class="border-b border-[var(--people-border)] bg-muted/5 p-4"
          >
            <div class="flex items-start justify-between gap-3">
              <div>
                <p class="text-sm font-semibold">
                  {{ new Intl.DateTimeFormat(intlLocale, { weekday: 'long', day: 'numeric', month: 'short', year: 'numeric' }).format(selectedMobileDay.date) }}
                </p>
                <p
                  v-if="selectedMobileDay.record"
                  class="mt-1 text-xs text-muted tabular-nums"
                >
                  {{ formatTime(selectedMobileDay.record.punch_in) }} – {{ formatTime(selectedMobileDay.record.punch_out) }} · {{ formatDuration(selectedMobileDay.record.worked_minutes) }}
                </p>
                <p
                  v-else
                  class="mt-1 text-xs text-muted"
                >
                  {{ t('attendance.noRecordForDay') }}
                </p>
              </div>
              <AttendanceStatusBadge
                v-if="selectedMobileDay.record"
                :status="selectedMobileDay.record.status"
              />
            </div>
            <div
              v-if="selectedMobileDay.record && (selectedMobileDay.record.late_minutes || selectedMobileDay.record.early_exit_minutes || ['MISSED_PUNCH', 'ABSENT'].includes(selectedMobileDay.record.status) || hasPendingCorrection(selectedMobileDay.record.id))"
              class="mt-3 flex flex-wrap items-center gap-3 text-xs text-muted"
            >
              <span v-if="selectedMobileDay.record.late_minutes">{{ selectedMobileDay.record.late_minutes }}m {{ t('attendance.late') }}</span>
              <span v-if="selectedMobileDay.record.early_exit_minutes">{{ selectedMobileDay.record.early_exit_minutes }}m {{ t('attendance.earlyExit') }}</span>
              <button
                v-if="canRequestCorrection && ['MISSED_PUNCH', 'ABSENT'].includes(selectedMobileDay.record.status) && !hasPendingCorrection(selectedMobileDay.record.id)"
                type="button"
                class="font-semibold text-primary hover:underline"
                @click="openCorrection(selectedMobileDay.record)"
              >
                {{ t('attendance.requestCorrection') }}
              </button>
              <span
                v-else-if="hasPendingCorrection(selectedMobileDay.record.id)"
                class="font-medium text-amber-700 dark:text-amber-300"
              >{{ t('attendance.correctionPending') }}</span>
            </div>
          </div>

          <div
            v-if="!pending && !records.length"
            class="p-6 text-center"
          >
            <p class="text-sm font-semibold">
              {{ t('attendance.noRecordsTitle') }}
            </p>
            <p class="mt-1 text-xs text-muted">
              {{ t('attendance.noRecordsDescription') }}
            </p>
          </div>
        </div>
      </section>
    </template>

    <UModal
      :open="!!correctionRecord"
      :title="t('attendance.correctionModal.title')"
      :description="t('attendance.correctionModal.description')"
      @update:open="value => { if (!value) correctionRecord = null }"
    >
      <template #body>
        <div class="mt-6 grid gap-4 sm:grid-cols-2">
          <UFormField :label="t('attendance.correctionModal.punchInLabel')">
            <UInput
              v-model="correction.requested_punch_in"
              class="w-full"
              type="time"
              size="lg"
            />
          </UFormField><UFormField :label="t('attendance.correctionModal.punchOutLabel')">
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
          :label="t('common.reason')"
          :help="t('attendance.correctionModal.reasonHelp')"
          required
        >
          <UTextarea
            v-model="correction.reason"
            class="w-full"
            :rows="4"
            :placeholder="t('attendance.correctionModal.reasonPlaceholder')"
          />
        </UFormField>
        <UAlert
          v-if="correction.reason && correction.reason.trim().length < 5"
          class="mt-4"
          color="warning"
          variant="soft"
          :description="t('common.min5Chars')"
        />
        <div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <UButton
            color="neutral"
            variant="soft"
            @click="correctionRecord = null"
          >
            {{ t('common.cancel') }}
          </UButton><UButton
            icon="i-lucide-send"
            :loading="correctionLoading"
            :disabled="correctionLoading || correction.reason.trim().length < 5"
            @click="submitCorrection"
          >
            {{ t('common.submitRequest') }}
          </UButton>
        </div>
      </template>
    </UModal>
    <ListPagination
      v-if="!personalView && scopedRecords"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="scopedRecords?.total || 0"
      :total-pages="scopedRecords?.total_pages"
      :loading="scopedPending"
    />
    <section
      v-if="personalView && attendanceData?.corrections"
      class="mt-6"
    >
      <h3 class="font-semibold">
        {{ t('attendance.correctionRequestsHeading') }}
      </h3>
      <UEmpty
        v-if="!attendanceData.corrections.items.length"
        :title="t('attendance.noCorrectionsTitle')"
      />
      <article
        v-for="item in attendanceData.corrections.items"
        :key="item.id"
        class="flex items-center justify-between gap-3 border-b border-default py-3"
      >
        <div class="min-w-0">
          <p class="text-sm font-medium">
            {{ item.reason }}
          </p>
        </div>
        <div class="flex shrink-0 items-center gap-2">
          <StatusBadge
            :status="item.status"
            :tooltip="item.rejection_reason || (item.requested_at ? t('attendance.requestedAtTooltip', { date: item.requested_at.slice(0, 10) }) : undefined)"
          />
        </div>
      </article>
    </section>
    <ListPagination
      v-if="personalView && attendanceData?.corrections"
      v-model:page="correctionList.page.value"
      v-model:page-size="correctionList.pageSize.value"
      :total="attendanceData?.corrections?.total || 0"
      :total-pages="attendanceData?.corrections?.total_pages"
      :loading="pending"
    />
  </div>
</template>
