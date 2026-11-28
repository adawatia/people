<script setup lang="ts">
import type { OwnerDashboard, OwnerExceptionResponse } from '#shared/types/dashboard'

const { t, locale } = useI18n()
const intlLocale = computed(() => locale.value === 'hi' ? 'hi-IN' : 'en-IN')
const chartTheme = useChartTheme()
const mode = useColorMode()
const api = useHrmsApi()
const today = new Date().toISOString().slice(0, 10)
const rangeStart = new Date(Date.now() - 29 * 86_400_000).toISOString().slice(0, 10)
const ownerFilters = useListState({ from_date: rangeStart, to_date: today, unit_id: '0' }, 'owner_')
const fromDate = ownerFilters.field('from_date')
const toDate = ownerFilters.field('to_date')
const unitId = computed({
  get: () => Number(ownerFilters.field('unit_id').value) || 0,
  set: (value) => { ownerFilters.field('unit_id').value = value > 0 ? String(value) : '0' }
})
const dateError = computed(() => {
  if (!fromDate.value || !toDate.value) return t('owner.dateErrors.missing')
  const start = Date.parse(fromDate.value)
  const end = Date.parse(toDate.value)
  if (!Number.isFinite(start) || !Number.isFinite(end)) return t('owner.dateErrors.invalid')
  if (start > end) return t('owner.dateErrors.order')
  if ((end - start) / 86_400_000 > 366) return t('owner.dateErrors.range')
  return ''
})
const filtersChanged = computed(() => fromDate.value !== rangeStart || toDate.value !== today || unitId.value !== 0)
const applied = ref({ from: rangeStart, to: today, unit: 0 })
watch([fromDate, toDate, unitId], () => {
  if (dateError.value) return
  const next = { from: fromDate.value, to: toDate.value, unit: unitId.value }
  if (JSON.stringify(next) !== JSON.stringify(applied.value)) applied.value = next
})
function resetFilters() {
  ownerFilters.clear()
}
const { data: response, pending, error, refresh } = useLazyAsyncData(
  'owner-dashboard',
  () => api.request<OwnerDashboard>('dashboard/owner', { query: { from_date: applied.value.from, to_date: applied.value.to, unit_id: applied.value.unit || undefined } }),
  { watch: [applied] }
)
const lastData = shallowRef<OwnerDashboard>()
const loadedUnit = ref(0)
watch(response, (value) => {
  if (value) {
    lastData.value = value
    loadedUnit.value = applied.value.unit
  }
}, { immediate: true })
const data = computed(() => response.value || lastData.value)
const performanceRows = computed(() => (loadedUnit.value ? data.value?.departments : data.value?.units) || [])
const selectedDayLabel = computed(() => new Intl.DateTimeFormat(intlLocale.value, { day: 'numeric', month: 'short' }).format(new Date(`${data.value?.to_date || applied.value.to}T00:00:00`)))
const formatHours = (minutes: number) => `${(minutes / 60).toFixed(1)}${t('dashboard.hoursShort')}`
const exceptionKind = ref<'absent' | 'late' | 'late_or_missed_punch' | 'missed_punch' | 'on_leave' | 'pending_request'>('absent')
const exceptionPage = ref(1)
const showExceptions = ref(false)
const exceptionTrigger = shallowRef<HTMLElement>()
const { data: exceptions, pending: exceptionsPending, error: exceptionsError, refresh: refreshExceptions } = useLazyAsyncData(
  'owner-dashboard-exceptions',
  () => api.request<OwnerExceptionResponse>('dashboard/owner/exceptions', { query: { kind: exceptionKind.value, target_date: data.value?.to_date || applied.value.to, unit_id: loadedUnit.value || undefined, page: exceptionPage.value } }),
  { immediate: false }
)
async function openExceptions(kind: typeof exceptionKind.value, event: MouseEvent) {
  exceptionTrigger.value = event.currentTarget as HTMLElement
  exceptionKind.value = kind
  exceptionPage.value = 1
  showExceptions.value = true
  await refreshExceptions()
}
async function changeExceptionPage(delta: number) {
  if (exceptionsPending.value) return
  exceptionPage.value += delta
  await refreshExceptions()
}
watch(showExceptions, async (open) => {
  if (!open) {
    await nextTick()
    exceptionTrigger.value?.focus()
  }
})
const exceptionLabels = computed(() => ({
  absent: t('owner.exceptions.absent'),
  late_or_missed_punch: t('owner.exceptions.lateOrMissed'),
  on_leave: t('owner.exceptions.onLeave'),
  pending_request: t('owner.exceptions.pending'),
  late: t('owner.exceptions.late'),
  missed_punch: t('owner.exceptions.missed')
}))
const metrics = computed(() => [
  { label: t('owner.metrics.activeWorkforce'), value: data.value?.summary.active_headcount ?? 0, icon: 'i-lucide-users-round' },
  { label: t('owner.metrics.presentOn', { date: selectedDayLabel.value }), value: data.value?.summary.present ?? 0, icon: 'i-lucide-circle-check-big' },
  { label: t('owner.metrics.absentOn', { date: selectedDayLabel.value }), value: data.value?.summary.absent ?? 0, icon: 'i-lucide-calendar-x-2' },
  { label: t('owner.metrics.onLeave'), value: data.value?.summary.on_leave ?? 0, icon: 'i-lucide-calendar-heart' },
  { label: t('owner.metrics.attendanceRate'), value: `${data.value?.summary.attendance_rate ?? 0}%`, icon: 'i-lucide-chart-no-axes-combined' },
  { label: t('owner.metrics.openExceptions'), value: data.value?.summary.late_or_missed_punches ?? 0, icon: 'i-lucide-triangle-alert' }
])
const trendOption = computed<ECOption>(() => {
  const dark = mode.value === 'dark'
  const text = dark ? '#afc0b3' : '#617168'
  return {
    animation: false,
    backgroundColor: 'transparent',
    textStyle: { fontFamily: 'system-ui, sans-serif', color: text },
    tooltip: { confine: true, trigger: 'axis' },
    legend: { bottom: 0, textStyle: { color: text }, itemWidth: 12, itemHeight: 12 },
    grid: { left: 36, right: 12, top: 16, bottom: 76, containLabel: true },
    xAxis: { type: 'category', axisLabel: { color: text, hideOverlap: true }, data: data.value?.trend.map(item => new Intl.DateTimeFormat(intlLocale.value, { day: 'numeric', month: 'short' }).format(new Date(`${item.date}T00:00:00`))) || [] },
    yAxis: { type: 'value', minInterval: 1, axisLabel: { color: text }, splitLine: { lineStyle: { color: dark ? '#37483b' : '#d7e0d9' } } },
    series: [
      { name: t('status.PRESENT'), type: 'bar', stack: 'attendance', data: data.value?.trend.map(item => item.present) || [], itemStyle: { color: dark ? '#8ad5a4' : '#1d613a' } },
      { name: t('status.ABSENT'), type: 'bar', stack: 'attendance', data: data.value?.trend.map(item => item.absent) || [], itemStyle: { color: dark ? '#fda4af' : '#b42336' } },
      { name: t('status.ON_LEAVE'), type: 'bar', stack: 'attendance', data: data.value?.trend.map(item => item.on_leave) || [], itemStyle: { color: dark ? '#b4e6c3' : '#287448' } },
      { name: t('owner.trendOffHoliday'), type: 'bar', stack: 'attendance', data: data.value?.trend.map(item => item.weekly_off_or_holiday) || [], itemStyle: { color: text } }
    ]
  }
})
</script>

<template>
  <section
    class="dashboard-owner"
    aria-label="Organization analytics"
  >
    <div
      class="dashboard-filters"
      :aria-label="t('owner.filtersAria')"
    >
      <UFormField
        :label="t('owner.startDate')"
        :error="dateError || undefined"
      >
        <UInput
          v-model="fromDate"
          type="date"
          :aria-label="t('owner.startDate')"
          :aria-invalid="Boolean(dateError)"
          aria-describedby="analytics-date-error"
          class="w-full"
        />
      </UFormField>
      <UFormField :label="t('owner.endDate')">
        <UInput
          v-model="toDate"
          type="date"
          :aria-label="t('owner.endDate')"
          :aria-invalid="Boolean(dateError)"
          aria-describedby="analytics-date-error"
          class="w-full"
        />
      </UFormField>
      <div class="dashboard-filter-unit">
        <label
          class="text-sm font-medium"
          for="analytics-unit"
        >{{ t('workflows.fields.unit') }}</label>
        <div class="dashboard-filter-unit-controls">
          <RemoteSelect
            id="analytics-unit"
            v-model="unitId"
            endpoint="org/units"
            :label="t('workflows.fields.allUnits')"
          />
          <UButton
            v-if="unitId"
            color="neutral"
            variant="ghost"
            :aria-label="t('owner.clearUnit')"
            @click="unitId = 0"
          >
            {{ t('owner.clearUnit') }}
          </UButton>
        </div>
      </div>
      <p
        v-if="dateError"
        id="analytics-date-error"
        class="dashboard-filter-error"
        role="alert"
      >
        {{ dateError }}
      </p>
      <div class="dashboard-filter-actions">
        <UButton
          icon="i-lucide-refresh-cw"
          color="primary"
          variant="soft"
          :loading="pending"
          :disabled="pending || Boolean(dateError)"
          @click="() => refresh()"
        >
          {{ t('common.refresh') }}
        </UButton>
        <UButton
          v-if="filtersChanged"
          icon="i-lucide-rotate-ccw"
          color="neutral"
          variant="ghost"
          @click="resetFilters"
        >
          {{ t('common.resetFilters') }}
        </UButton>
        <span
          v-if="pending"
          class="dashboard-sync"
          role="status"
        >{{ data ? t('owner.updating') : t('owner.loading') }}</span>
      </div>
    </div>
    <p class="dashboard-sync">
      {{ t('owner.lastSynced', { value: data?.attendance_last_synced_at ? new Intl.DateTimeFormat(intlLocale, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(data.attendance_last_synced_at)) : data ? t('owner.noSyncTimestamp') : t('owner.unavailable') }) }}
    </p>
    <UAlert
      v-if="error"
      color="error"
      :title="t('owner.loadErrorTitle')"
      :description="t('owner.loadErrorDesc')"
      :actions="[{ label: t('owner.retryAnalytics'), disabled: pending || Boolean(dateError), onClick: () => refresh() }]"
    />
    <DashboardSummary
      :items="metrics"
      variant="executive"
      :pending="pending"
      :unavailable="!data"
    />
    <div class="dashboard-columns dashboard-columns--owner">
      <section
        class="dashboard-panel"
        :aria-busy="pending"
      >
        <h2>{{ t('owner.trendHeading') }}</h2>
        <p class="dashboard-description">
          {{ t('owner.trendDesc') }}
        </p>
        <USkeleton
          v-if="pending && !data"
          class="dashboard-chart"
        />
        <ClientOnly v-else-if="data">
          <VChart
            :theme="chartTheme"
            class="dashboard-chart"
            :option="trendOption"
            autoresize
          />
          <template #fallback>
            <USkeleton class="dashboard-chart" />
          </template>
        </ClientOnly>
        <div
          v-else
          class="dashboard-empty"
        >
          <p>{{ t('owner.trendUnavailable') }}</p>
        </div>
      </section>
      <section class="dashboard-panel">
        <h2>{{ t('dashboard.stats.needsAttention') }}</h2>
        <p class="dashboard-description">
          {{ t('owner.attentionDesc') }}
        </p>
        <div class="dashboard-attention">
          <button
            type="button"
            :disabled="!data || pending"
            @click="openExceptions('absent', $event)"
          >
            <span>{{ t('owner.attentionAbsent', { count: data?.summary.absent ?? '—', date: selectedDayLabel }) }}</span><UIcon
              name="i-lucide-arrow-up-right"
              class="size-4 shrink-0"
            />
          </button>
          <button
            type="button"
            :disabled="!data || pending"
            @click="openExceptions('late_or_missed_punch', $event)"
          >
            <span>{{ t('owner.attentionLateMissed', { count: data?.summary.late_or_missed_punches ?? '—' }) }}</span><UIcon
              name="i-lucide-arrow-up-right"
              class="size-4 shrink-0"
            />
          </button>
          <button
            type="button"
            :disabled="!data || pending"
            @click="openExceptions('on_leave', $event)"
          >
            <span>{{ t('owner.attentionOnLeave', { count: data?.summary.on_leave ?? '—' }) }}</span><UIcon
              name="i-lucide-arrow-up-right"
              class="size-4 shrink-0"
            />
          </button>
          <button
            type="button"
            :disabled="!data || pending"
            @click="openExceptions('pending_request', $event)"
          >
            <span>{{ t('owner.attentionPending', { count: data?.summary.pending_requests ?? '—' }) }}</span><UIcon
              name="i-lucide-arrow-up-right"
              class="size-4 shrink-0"
            />
          </button>
        </div>
        <div class="dashboard-overtime">
          <p>{{ t('owner.approvedOvertimePeriod') }}</p><strong>{{ data ? formatHours(data.summary.approved_overtime_minutes) : '—' }}</strong>
        </div>
      </section>
    </div>
    <section
      class="dashboard-panel dashboard-performance"
      :aria-busy="pending"
    >
      <div class="dashboard-performance-heading">
        <h2>{{ loadedUnit ? t('owner.deptPerformance') : t('owner.unitPerformance') }}</h2><p class="dashboard-description">
          {{ t('owner.performanceDesc') }}
        </p>
      </div>
      <USkeleton
        v-if="pending && !data"
        class="m-5 h-32"
      />
      <template v-else-if="performanceRows.length">
        <div
          class="dashboard-performance-table"
          tabindex="0"
          :aria-label="t('owner.performanceTableAria')"
        >
          <table>
            <caption class="sr-only">
              {{ loadedUnit ? t('owner.deptPerformance') : t('owner.unitPerformance') }}
            </caption><thead>
              <tr>
                <th scope="col">
                  {{ t('owner.cols.group') }}
                </th><th scope="col">
                  {{ t('owner.cols.headcount') }}
                </th><th scope="col">
                  {{ t('status.PRESENT') }}
                </th><th scope="col">
                  {{ t('status.ABSENT') }}
                </th><th scope="col">
                  {{ t('nav.leave') }}
                </th><th scope="col">
                  {{ t('owner.cols.exceptions') }}
                </th><th scope="col">
                  {{ t('nav.attendance') }}
                </th><th scope="col">
                  {{ t('nav.overtime') }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in performanceRows"
                :key="row.id"
              >
                <th scope="row">
                  {{ row.name }}
                </th><td>{{ row.headcount }}</td><td>{{ row.present }}</td><td>{{ row.absent }}</td><td>{{ row.on_leave }}</td><td>{{ row.exceptions }}</td><td>{{ row.attendance_rate }}%</td><td>{{ formatHours(row.approved_overtime_minutes) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="dashboard-performance-records">
          <article
            v-for="row in performanceRows"
            :key="row.id"
            class="dashboard-performance-record"
          >
            <h3>{{ row.name }}</h3><dl><div><dt>{{ t('owner.cols.headcount') }}</dt><dd>{{ row.headcount }}</dd></div><div><dt>{{ t('status.PRESENT') }}</dt><dd>{{ row.present }}</dd></div><div><dt>{{ t('status.ABSENT') }}</dt><dd>{{ row.absent }}</dd></div><div><dt>{{ t('nav.leave') }}</dt><dd>{{ row.on_leave }}</dd></div><div><dt>{{ t('owner.cols.exceptions') }}</dt><dd>{{ row.exceptions }}</dd></div><div><dt>{{ t('nav.attendance') }}</dt><dd>{{ row.attendance_rate }}%</dd></div><div><dt>{{ t('nav.overtime') }}</dt><dd>{{ formatHours(row.approved_overtime_minutes) }}</dd></div></dl>
          </article>
        </div>
      </template>
      <div
        v-else
        class="dashboard-empty"
      >
        <p>{{ data ? t('owner.noOperationalRecords') : t('owner.performanceUnavailable') }}</p>
      </div>
    </section>
    <section
      class="sr-only"
      :aria-label="t('owner.trendDataLabel')"
    >
      <table>
        <caption>{{ t('owner.trendDataLabel') }}</caption><thead><tr><th>{{ t('owner.cols.date') }}</th><th>{{ t('status.PRESENT') }}</th><th>{{ t('status.ABSENT') }}</th><th>{{ t('owner.metrics.onLeave') }}</th><th>{{ t('owner.trendOffHoliday') }}</th></tr></thead><tbody>
          <tr
            v-for="point in data?.trend"
            :key="point.date"
          >
            <td>{{ point.date }}</td><td>{{ point.present }}</td><td>{{ point.absent }}</td><td>{{ point.on_leave }}</td><td>{{ point.weekly_off_or_holiday }}</td>
          </tr>
        </tbody>
      </table>
    </section>
    <UModal
      v-model:open="showExceptions"
      :title="exceptionLabels[exceptionKind]"
      :description="`${t('owner.drilldownDesc')} · ${selectedDayLabel}`"
      close
      :ui="{ close: 'min-h-11 min-w-11', body: 'max-h-[70dvh] overflow-y-auto' }"
    >
      <template #close>
        <UButton
          icon="i-lucide-x"
          color="neutral"
          variant="ghost"
          :aria-label="t('owner.closeExceptions')"
          class="min-h-11 min-w-11"
          @click="showExceptions = false"
        />
      </template>
      <template #body>
        <div
          class="dashboard-exceptions"
          :aria-busy="exceptionsPending"
        >
          <div
            v-if="exceptionsPending"
            class="space-y-3"
          >
            <p
              role="status"
              class="dashboard-sync"
            >
              {{ t('owner.loadingEmployees') }}
            </p><USkeleton
              v-for="i in 3"
              :key="i"
              class="h-16 w-full"
            />
          </div>
          <UAlert
            v-else-if="exceptionsError"
            :title="t('owner.exceptionsLoadError')"
            color="error"
            :actions="[{ label: t('owner.retryExceptions'), onClick: () => refreshExceptions() }]"
          />
          <div
            v-else-if="!exceptions?.items.length"
            class="dashboard-empty"
          >
            <p>{{ t('owner.noMatchingExceptions') }}</p>
          </div>
          <template v-else>
            <NuxtLink
              v-for="employee in exceptions.items"
              :key="employee.id"
              :to="`/employees/${employee.id}`"
              class="dashboard-exception-link"
            ><p>{{ employee.full_name || `${employee.first_name} ${employee.last_name || ''}` }}</p><small>{{ employee.employee_code }} · {{ employee.department_name || t('owner.noDepartment') }} · {{ employee.unit_name || t('owner.noUnit') }}</small></NuxtLink>
          </template>
          <div
            v-if="exceptions && !exceptionsError"
            class="dashboard-pagination"
          >
            <p>{{ t('common.pageOf', { page: exceptions.page, pages: exceptions.total_pages || 1 }) }} · {{ exceptions.total }} {{ t('reports.employeesLabel') }}</p><div>
              <UButton
                color="neutral"
                variant="outline"
                :disabled="exceptionsPending || exceptionPage <= 1"
                @click="changeExceptionPage(-1)"
              >
                {{ t('common.previous') }}
              </UButton><UButton
                color="neutral"
                variant="outline"
                :disabled="exceptionsPending || exceptionPage >= exceptions.total_pages"
                @click="changeExceptionPage(1)"
              >
                {{ t('common.next') }}
              </UButton>
            </div>
          </div>
        </div>
      </template>
    </UModal>
  </section>
</template>
