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
    toast.add({ title: t('common.copiedReference', { id }), color: 'success' })
  }
}
const employeeId = computed(() => auth.user.value?.employee_id)
const selfService = computed(() => workspace.current.value === 'MY')
const list = useListState({ month: new Date().toISOString().slice(0, 7), status: 'ALL', sort_order: 'desc' })
const selectedMonth = list.field('month')
const statusFilter = list.field('status')
const page = list.page
const search = list.search
const { data: rawData, pending, error, refresh } = useLazyAsyncData('my-overtime', async (_app, { signal }) => {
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
const hours = (minutes?: number | null) => typeof minutes === 'number' && !Number.isNaN(minutes)
  ? `${Math.floor(minutes / 60)}${t('dashboard.hoursShort')} ${minutes % 60}${t('overtime.minutesShort')}`
  : `0${t('dashboard.hoursShort')} 0${t('overtime.minutesShort')}`
const overtimeChartOption = computed<ECOption>(() => ({
  backgroundColor: 'transparent',
  animation: false,
  textStyle: { color: chartTheme.value ? '#afc0b3' : '#617168' },
  tooltip: { confine: true, trigger: 'axis', valueFormatter: value => `${value} ${t('overtime.hoursUnit')}` },
  grid: { top: 20, right: 16, bottom: 28, left: 42 },
  xAxis: { type: 'category', data: [t('overtime.calculated'), t('workflow.status.APPROVED')] },
  yAxis: { type: 'value', name: t('overtime.hoursAxis') },
  series: [{
    name: t('nav.overtime'),
    type: 'bar',
    barMaxWidth: 64,
    data: [
      { value: Number(((data.value?.summary?.total_calculated_minutes || 0) / 60).toFixed(1)), itemStyle: { color: chartTheme.value ? '#b4e6c3' : '#287448' } },
      { value: Number(((data.value?.summary?.total_approved_minutes || 0) / 60).toFixed(1)), itemStyle: { color: chartTheme.value ? '#8ad5a4' : '#1d613a' } }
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
          {{ selfService ? t('overtime.myTitle') : t('overtime.recordsTitle') }}
        </h1><p class="mt-2 text-sm text-muted">
          {{ selfService ? t('overtime.selfSubtitle') : t('overtime.scopedSubtitle') }}
        </p>
      </div>
      <div class="flex flex-wrap items-end gap-2">
        <UFormField :label="t('reports.fields.month')">
          <UInput
            v-model="selectedMonth"
            type="month"
            min="2000-01"
            max="2100-12"
            :aria-label="t('reports.fields.month')"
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
          {{ t('common.resetFilters') }}
        </UButton>
      </div>
    </div>
    <UAlert
      v-if="selfService && !employeeId"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-user-round-x"
      :title="t('common.noLinkedEmployeeTitle')"
    />
    <UAlert
      v-else-if="error"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('common.updatesLoadErrorTitle')"
      :description="t('overtime.loadErrorDesc')"
      :actions="[{ label: t('overtime.refreshOvertime'), onClick: () => refresh() }]"
    />
    <template v-if="(selfService ? employeeId : true) && (data || pending)">
      <DashboardSummary
        v-if="selfService"
        :label="t('overtime.summaryAria')"
        class="mt-6"
        variant="compact"
        :pending="pending"
        :unavailable="!data?.summary"
        :items="[
          { label: t('overtime.calculated'), value: hours(data?.summary?.total_calculated_minutes || 0), icon: 'i-lucide-timer' },
          { label: t('workflow.status.APPROVED'), value: hours(data?.summary?.total_approved_minutes || 0), icon: 'i-lucide-circle-check' },
          { label: t('overtime.pendingReviews'), value: data?.summary?.pending_count || 0, icon: 'i-lucide-hourglass' }
        ]"
      />
      <section
        v-if="selfService"
        class="people-card mt-7 p-5 sm:px-6"
      >
        <h3 class="font-semibold">
          {{ t('overtime.hoursHeading') }}
        </h3>
        <p class="mt-1 text-sm text-muted">
          {{ t('overtime.hoursSubtitle') }}
        </p>
        <ClientOnly>
          <VChart
            :theme="chartTheme"
            class="mt-4 h-56 w-full"
            :option="overtimeChartOption"
            autoresize
            :aria-label="t('overtime.chartAria')"
          />
          <template #fallback>
            <USkeleton class="mt-4 h-56 w-full" />
          </template>
        </ClientOnly>
      </section>
      <section class="people-card mt-7 overflow-hidden">
        <div class="flex flex-col gap-4 border-b border-[var(--people-border)] p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h3 class="font-semibold">
              {{ t('overtime.recordsTitle') }}
            </h3><p class="mt-1 text-sm text-muted">
              {{ t('overtime.recordsSubtitle') }}
            </p>
          </div>
        </div>
        <ListControls
          v-model:search="search"
          v-model:sort-by="list.sortBy.value"
          v-model:sort-order="list.sortOrder.value"
          :active="list.active.value"
          :sorts="[{ label: t('overtime.attendanceDate'), value: 'attendance_date' }, { label: t('common.status'), value: 'status' }]"
          :search-placeholder="selfService ? t('overtime.searchPlaceholder') : t('reports.searchPlaceholder')"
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
              {{ option === 'ALL' ? t('common.allStatuses') : t(`workflow.status.${option}`) }}
            </UButton>
          </template>
        </ListControls>
        <div
          v-if="pending && !data"
          class="space-y-3 p-5"
        >
          <USkeleton
            v-for="i in 4"
            :key="i"
            class="h-16 w-full"
          />
        </div>
        <ListEmptyState
          v-else-if="!error && !filtered.length"
          :title="t('overtime.emptyTitle')"
          :description="t('overtime.emptyDesc')"
          :filtered="list.active.value"
          icon="i-lucide-timer-off"
          @reset="list.clear"
        />
        <div
          v-else-if="filtered.length"
          class="divide-y divide-[var(--people-border)]"
        >
          <article
            v-for="item in filtered"
            :key="item.id"
            class="grid gap-4 p-5 sm:grid-cols-[1fr_auto_auto] sm:items-center sm:px-6"
          >
            <div>
              <p class="font-medium">
                {{ selfService ? item.attendance_date || t('overtime.attendanceRecordFallback', { id: item.attendance_record_id }) : item.employee_name || t('common.employeeFallback', { id: item.employee_id }) }}
              </p><p class="mt-1 text-xs text-muted">
                {{ item.employee_code }} · {{ item.attendance_date }} · {{ t('overtime.referenceLabel', { id: item.id }) }}
              </p>
            </div><div class="grid grid-cols-2 gap-5 text-sm sm:text-right">
              <div>
                <p class="text-xs text-muted">
                  {{ t('overtime.calculated') }}
                </p><p class="mt-1 font-semibold tabular-nums">
                  {{ hours(item.calculated_minutes) }}
                </p>
              </div><div>
                <p class="text-xs text-muted">
                  {{ t('workflow.status.APPROVED') }}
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
                  { label: t('common.copyReference', { id: item.id }), icon: 'i-lucide-copy', onSelect: () => copyOvertimeId(item.id) }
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
              class="text-sm text-error sm:col-span-3"
            >
              {{ item.rejection_reason }}
            </p>
          </article>
        </div>
        <div
          v-if="data?.records"
          class="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--people-border)] p-5"
        >
          <p class="text-sm text-muted">
            {{ t('overtime.recordsSummary', { total: data.records.total, page: data.records.page, pages: data.records.total_pages }) }}
          </p>
          <div class="flex gap-2">
            <UButton
              color="neutral"
              variant="soft"
              :disabled="pending || !data.records.has_prev"
              @click="page -= 1"
            >
              {{ t('common.previous') }}
            </UButton>
            <UButton
              color="neutral"
              variant="soft"
              :disabled="pending || !data.records.has_next"
              @click="page += 1"
            >
              {{ t('common.next') }}
            </UButton>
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
