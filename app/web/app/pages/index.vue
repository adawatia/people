<script setup lang="ts">
import type { DashboardMetrics, EmployeeDashboardShift } from '#shared/types/dashboard'

const { t, locale } = useI18n()
useSeoMeta({ title: () => t('nav.dashboard') })
const auth = useAuth()
const api = useHrmsApi()
const workspace = useWorkspace()
const intlLocale = computed(() => locale.value === 'hi' ? 'hi-IN' : 'en-IN')
const technicalNoticeOpen = useCookie<boolean>('people_technical_notice_open', {
  default: () => true,
  maxAge: 60 * 60 * 24 * 30,
  sameSite: 'lax'
})
const isTechnicalAdmin = computed(() => Boolean(auth.user.value?.is_superuser))
const isExecutiveWorkspace = computed(() => workspace.current.value === 'EXECUTIVE')
const scopeType = computed(() => auth.scopeType.value)
const hasTeamScope = computed(() => workspace.current.value === 'TEAM' || workspace.current.value === 'HR')
const canReviewApprovals = computed(() => ['leave.approve', 'work_arrangement.approve'].some(auth.hasPermission))
const teamLabel = computed(() => scopeType.value === 'ORGANIZATION' ? t('dashboard.orgMembers') : scopeType.value === 'UNIT' ? t('dashboard.unitMembers') : scopeType.value === 'DEPARTMENT' ? t('dashboard.deptMembers') : t('nav.employees'))
const dashboardTitle = computed(() => isTechnicalAdmin.value ? t('dashboard.titles.technical') : workspace.current.value === 'EXECUTIVE' ? t('dashboard.titles.executive') : workspace.current.value === 'HR' ? t('dashboard.titles.hr') : workspace.current.value === 'TEAM' ? t('dashboard.titles.team') : t('dashboard.titles.employee'))
const dashboardSubtitle = computed(() => isTechnicalAdmin.value ? t('dashboard.subtitles.technical') : workspace.current.value === 'EXECUTIVE' ? t('dashboard.subtitles.executive') : workspace.current.value === 'HR' ? t('dashboard.subtitles.hr', { scope: t(`dashboard.scopes.${scopeType.value === 'ORGANIZATION' ? 'organization' : 'unit'}`) }) : workspace.current.value === 'TEAM' ? t('dashboard.subtitles.team') : t('dashboard.subtitles.employee'))
const greeting = computed(() => {
  const hour = new Date().getHours()
  return hour < 12 ? t('dashboard.greeting.morning') : hour < 17 ? t('dashboard.greeting.afternoon') : t('dashboard.greeting.evening')
})
const { data: response, pending, error, refresh } = useLazyAsyncData('dashboard-metrics', () => api.request<DashboardMetrics>('dashboard/metrics'), { immediate: !isTechnicalAdmin.value && !isExecutiveWorkspace.value })
watch(() => workspace.current.value, () => {
  if (!isTechnicalAdmin.value && !isExecutiveWorkspace.value) void refresh()
})
const lastData = shallowRef<DashboardMetrics>()
watch(response, (value) => {
  if (value) lastData.value = value
}, { immediate: true })
const data = computed(() => response.value || lastData.value)
const { data: technicalResponse, pending: technicalPending, error: technicalError, refresh: refreshTechnical } = useLazyAsyncData('technical-admin-metrics', () => api.request<{ users: number, employees: number, units: number, departments: number, designations: number }>('dashboard/technical-metrics'), { immediate: isTechnicalAdmin.value })
const lastTechnical = shallowRef<typeof technicalResponse.value>()
watch(technicalResponse, (value) => {
  if (value) lastTechnical.value = value
}, { immediate: true })
const technicalMetrics = computed(() => technicalResponse.value || lastTechnical.value)
const technicalStats = computed(() => [
  { label: t('dashboard.stats.users'), value: technicalMetrics.value?.users ?? 0, icon: 'i-lucide-users-round' },
  { label: t('dashboard.stats.employees'), value: technicalMetrics.value?.employees ?? 0, icon: 'i-lucide-user-round' },
  { label: t('dashboard.stats.units'), value: technicalMetrics.value?.units ?? 0, icon: 'i-lucide-building-2' },
  { label: t('dashboard.stats.departments'), value: technicalMetrics.value?.departments ?? 0, icon: 'i-lucide-network' },
  { label: t('dashboard.stats.designations'), value: technicalMetrics.value?.designations ?? 0, icon: 'i-lucide-badge' }
])
const stats = computed(() => hasTeamScope.value
  ? [
      { label: teamLabel.value, value: data.value?.unitMetrics.totalHeadcount ?? 0, icon: 'i-lucide-users-round' },
      { label: t('dashboard.stats.presentToday'), value: data.value?.unitMetrics.presentCount ?? 0, icon: 'i-lucide-circle-check-big' },
      { label: t('dashboard.stats.onLeave'), value: data.value?.unitMetrics.leaveCount ?? 0, icon: 'i-lucide-calendar-heart' },
      { label: t('dashboard.stats.needsAttention'), value: (data.value?.unitMetrics.pendingLeaves ?? 0) + (data.value?.unitMetrics.pendingCorrections ?? 0), icon: 'i-lucide-inbox' }
    ]
  : [
      { label: t('dashboard.stats.presentMonth'), value: data.value?.employeeMetrics.monthlyPresent ?? 0, icon: 'i-lucide-circle-check-big' },
      { label: t('dashboard.stats.absentMonth'), value: data.value?.employeeMetrics.monthlyAbsent ?? 0, icon: 'i-lucide-calendar-x-2' },
      { label: t('dashboard.stats.leaveDays'), value: data.value?.employeeMetrics.monthlyLeave ?? 0, icon: 'i-lucide-calendar-heart' },
      { label: t('dashboard.stats.overtime'), value: `${data.value?.employeeMetrics.overtimeHours ?? 0}${t('dashboard.hoursShort')}`, icon: 'i-lucide-timer' }
    ])

const formatShiftTime = (value?: string) => value
  ? new Intl.DateTimeFormat(intlLocale.value, { hour: 'numeric', minute: '2-digit', hour12: true }).format(new Date(value))
  : '—'

const formatShiftDate = (shift?: EmployeeDashboardShift | null) => {
  if (!shift) return t('dashboard.noUpcomingAssignment')
  return new Intl.DateTimeFormat(intlLocale.value, { weekday: 'short', day: 'numeric', month: 'short' }).format(new Date(`${shift.shiftDate}T00:00:00`))
}

const shiftTimeRange = (shift?: EmployeeDashboardShift | null) => shift
  ? `${formatShiftTime(shift.startsAt)} – ${formatShiftTime(shift.endsAt)}`
  : t('dashboard.notAssigned')
</script>

<template>
  <div class="people-page dashboard-page">
    <header class="dashboard-heading">
      <div>
        <h1>{{ dashboardTitle }}</h1>
        <p>{{ dashboardSubtitle }}</p>
      </div>
      <div class="dashboard-meta">
        <span>{{ greeting }}, {{ auth.user.value?.first_name || auth.user.value?.username }}</span>
        <time>{{ new Intl.DateTimeFormat(intlLocale, { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date()) }}</time>
      </div>
    </header>

    <template v-if="isTechnicalAdmin">
      <UAlert
        v-if="technicalNoticeOpen"
        v-model:open="technicalNoticeOpen"
        color="info"
        variant="soft"
        icon="i-lucide-shield-check"
        close
        close-icon="i-lucide-x"
        :title="t('dashboard.technicalNoticeTitle')"
        :description="t('dashboard.technicalNoticeDesc')"
        :actions="[{ label: t('dashboard.openSysAdmin'), to: '/settings' }]"
      />
      <UAlert
        v-if="technicalError"
        color="error"
        :title="t('dashboard.technicalLoadError')"
        :actions="[{ label: t('common.retry'), onClick: () => refreshTechnical() }]"
      />
      <p
        v-if="technicalPending"
        class="dashboard-sync"
        role="status"
      >
        {{ technicalMetrics ? t('dashboard.updatingTechnical') : t('dashboard.loadingTechnical') }}
      </p>
      <DashboardSummary
        :items="technicalStats"
        variant="technical"
        :pending="technicalPending"
        :unavailable="!technicalMetrics"
      />
      <div class="dashboard-columns">
        <section class="dashboard-panel">
          <h2>{{ t('dashboard.titles.technical') }}</h2>
          <p class="dashboard-description">
            {{ t('dashboard.technicalPanelDesc') }}
          </p>
          <div class="dashboard-panel-actions">
            <UButton
              to="/settings"
              icon="i-lucide-shield-check"
            >
              {{ t('dashboard.accountSettings') }}
            </UButton>
          </div>
        </section>
        <section class="dashboard-panel">
          <h2>{{ t('dashboard.erpOwnershipTitle') }}</h2>
          <p class="dashboard-description">
            {{ t('dashboard.erpOwnershipDesc') }}
          </p>
          <div class="dashboard-panel-actions">
            <UButton
              to="/organization"
              color="neutral"
              variant="outline"
              icon="i-lucide-eye"
            >
              {{ t('dashboard.viewOrganization') }}
            </UButton>
          </div>
        </section>
      </div>
    </template>

    <DashboardOwnerDashboard v-else-if="isExecutiveWorkspace" />

    <template v-else>
      <UAlert
        v-if="error"
        color="error"
        :title="t('dashboard.refreshErrorTitle')"
        :description="t('dashboard.refreshErrorDesc')"
        :actions="[{ label: t('dashboard.refreshButton'), onClick: () => refresh() }]"
      />
      <p
        v-if="pending"
        class="dashboard-sync"
        role="status"
      >
        {{ data ? t('dashboard.updating') : t('dashboard.loading') }}
      </p>
      <DashboardSummary
        :items="stats"
        :pending="pending"
        :unavailable="!data"
      />
      <div class="dashboard-columns">
        <section
          v-if="!hasTeamScope"
          class="dashboard-panel"
          :aria-busy="pending"
        >
          <h2>{{ t('dashboard.yourShifts') }}</h2>
          <p class="dashboard-description">
            {{ t('dashboard.yourShiftsDesc') }}
          </p>
          <USkeleton
            v-if="pending && !data"
            class="mt-6 h-24 w-full"
          />
          <dl
            v-else-if="data"
            class="dashboard-details"
          >
            <div><dt>{{ t('dashboard.assignedShift') }}</dt><dd>{{ data.employeeMetrics.currentShift?.name || t('dashboard.notAssigned') }}</dd><small>{{ shiftTimeRange(data.employeeMetrics.currentShift) }}</small></div>
            <div><dt>{{ t('dashboard.upcomingShift') }}</dt><dd>{{ data.employeeMetrics.upcomingShift?.name || t('dashboard.noUpcomingShift') }}</dd><small>{{ data.employeeMetrics.upcomingShift ? `${formatShiftDate(data.employeeMetrics.upcomingShift)} · ${shiftTimeRange(data.employeeMetrics.upcomingShift)}` : t('dashboard.noUpcomingAssignment') }}</small></div>
          </dl>
          <p
            v-else
            class="dashboard-description"
          >
            {{ t('dashboard.shiftUnavailable') }}
          </p>
        </section>
        <section
          v-if="!hasTeamScope"
          class="dashboard-panel"
          :aria-busy="pending"
        >
          <div class="dashboard-section-heading">
            <div>
              <h2>{{ t('attendance.today') }}</h2><p class="dashboard-description">
                {{ t('dashboard.erpAttendanceDesc') }}
              </p>
            </div><UBadge
              v-if="data"
              :label="data.employeeMetrics.todayStatus ? t(`status.${data.employeeMetrics.todayStatus}`) : t('dashboard.notMarked')"
              color="neutral"
              variant="soft"
            />
          </div>
          <USkeleton
            v-if="pending && !data"
            class="mt-6 h-24 w-full"
          />
          <dl
            v-else-if="data"
            class="dashboard-details"
          >
            <div><dt>{{ t('dashboard.punchIn') }}</dt><dd>{{ data.employeeMetrics.punchIn || '—' }}</dd></div><div><dt>{{ t('dashboard.punchOut') }}</dt><dd>{{ data.employeeMetrics.punchOut || '—' }}</dd></div>
          </dl>
          <p
            v-else
            class="dashboard-description"
          >
            {{ t('dashboard.attendanceUnavailable') }}
          </p>
          <div class="dashboard-panel-actions">
            <UButton
              to="/attendance"
              color="neutral"
              variant="outline"
              icon="i-lucide-calendar-days"
            >
              {{ t('dashboard.viewAttendance') }}
            </UButton>
          </div>
        </section>
        <section
          v-if="hasTeamScope && canReviewApprovals"
          class="dashboard-panel"
          :aria-busy="pending"
        >
          <div class="dashboard-section-heading">
            <div>
              <h2>{{ t('dashboard.pendingApprovals') }}</h2><p class="dashboard-description">
                {{ t('dashboard.pendingApprovalsDesc') }}
              </p>
            </div><UButton
              to="/approvals"
              color="neutral"
              variant="ghost"
              trailing-icon="i-lucide-arrow-right"
            >
              {{ t('dashboard.viewAll') }}
            </UButton>
          </div>
          <USkeleton
            v-if="pending && !data"
            class="mt-6 h-36 w-full"
          />
          <div
            v-else-if="data?.pendingApprovals.length"
            class="dashboard-approval-list"
          >
            <div
              v-for="item in data.pendingApprovals.slice(0, 4)"
              :key="item.id"
              class="dashboard-approval-row"
            >
              <div><p>{{ item.employeeName || t('dashboard.employeeRequest') }}</p><small>{{ item.detail || item.type }}</small></div><time>{{ item.timeAgo }}</time>
            </div>
          </div>
          <div
            v-else-if="data"
            class="dashboard-empty"
          >
            <p>{{ t('dashboard.allCaughtUp') }}</p><small>{{ t('dashboard.noWaitingRequests') }}</small>
          </div>
          <p
            v-else
            class="dashboard-description"
          >
            {{ t('dashboard.approvalsUnavailable') }}
          </p>
        </section>
      </div>
    </template>
  </div>
</template>
