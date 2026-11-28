<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { LeaveApplication } from '#shared/types/leave'
import type { WorkArrangement } from '#shared/types/work-arrangement'
import type { OvertimePage, OvertimeRecord } from '#shared/types/overtime'
import type { PendingApprovalCounts } from '#shared/types/approval-flow'

type ApprovalTab = 'leave' | 'work' | 'overtime'

const { t, locale } = useI18n()
useSeoMeta({ title: () => t('nav.approvals') })
const intlLocale = computed(() => locale.value === 'hi' ? 'hi-IN' : 'en-IN')
const api = useHrmsApi()
const auth = useAuth()
const toast = useToast()
const assignedCounts = ref<PendingApprovalCounts>({ total: 0, leave: 0, work_arrangement: 0, overtime: 0 })
onMounted(() => {
  api.request<PendingApprovalCounts>('approval-flows/my-pending-counts')
    .then((counts) => { assignedCounts.value = counts })
    .catch(() => {})
})
const hasLeavePerm = computed(() => auth.hasPermission('leave.approve'))
const hasWorkPerm = computed(() => auth.hasPermission('work_arrangement.approve'))
const hasOvertimePerm = computed(() => auth.hasPermission('overtime.approve'))
const canLeave = computed(() => hasLeavePerm.value || assignedCounts.value.leave > 0)
const canRejectLeave = computed(() => auth.hasPermission('leave.reject') || assignedCounts.value.leave > 0)
const canWork = computed(() => hasWorkPerm.value || assignedCounts.value.work_arrangement > 0)
const canOvertime = computed(() => hasOvertimePerm.value || assignedCounts.value.overtime > 0)
const activeTab = ref<ApprovalTab>(canLeave.value ? 'leave' : canWork.value ? 'work' : 'overtime')
watch([canLeave, canWork, canOvertime], () => {
  if (activeTab.value === 'leave' && !canLeave.value) activeTab.value = canWork.value ? 'work' : 'overtime'
  if (activeTab.value === 'work' && !canWork.value) activeTab.value = canLeave.value ? 'leave' : 'overtime'
})
const actionKey = ref('')
const leaveReject = ref<LeaveApplication | null>(null)
const workReject = ref<WorkArrangement | null>(null)
const overtimeReject = ref<OvertimeRecord | null>(null)
const rejectionReason = ref('')
const leaveList = useListState({}, 'leave_')
const workList = useListState({}, 'work_')
const overtimeList = useListState({}, 'overtime_')
const leaveQueue = useAsyncData('leave-approval-queue', async (_app, { signal }) => {
  if (!canLeave.value) return null
  return api.request<PaginatedResponse<LeaveApplication>>('leaves/', {
    signal,
    query: { ...leaveList.query.value, status: 'PENDING,CANCELLATION_PENDING', actionable_only: !hasLeavePerm.value }
  })
}, { watch: [leaveList.query, canLeave] })
const workQueue = useAsyncData('work-arrangement-approval-queue', async (_app, { signal }) => {
  if (!canWork.value) return null
  return api.request<PaginatedResponse<WorkArrangement>>('work-arrangements/', {
    signal,
    query: { ...workList.query.value, status: 'PENDING', actionable_only: !hasWorkPerm.value }
  })
}, { watch: [workList.query, canWork] })
const overtimeQueue = useAsyncData('overtime-approval-queue', async (_app, { signal }) => {
  if (!canOvertime.value) return null
  return api.request<OvertimePage>('overtime/', {
    signal,
    query: { ...overtimeList.query.value, status: 'PENDING', actionable_only: !hasOvertimePerm.value }
  })
}, { watch: [overtimeList.query, canOvertime] })

function canActOnItem(item: { approval_summary?: { can_current_user_act?: boolean } | null }) {
  return item.approval_summary ? item.approval_summary.can_current_user_act !== false : true
}

function leaveCardMenu(item: LeaveApplication) {
  const actable = canActOnItem(item)
  return [
    [
      { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) }
    ],
    [
      {
        label: item.status === 'CANCELLATION_PENDING' ? t('approvals.approveEarlyReturn') : t('approvals.approveLeave'),
        icon: 'i-lucide-check',
        disabled: !actable || actionKey.value === `leave-${item.id}`,
        onSelect: () => approveLeave(item)
      },
      ...(canRejectLeave.value
        ? [{
            label: t('approvals.reject'),
            icon: 'i-lucide-x',
            disabled: !actable,
            onSelect: () => startReject(item, 'leave')
          }]
        : [])
    ]
  ]
}

function workCardMenu(item: WorkArrangement) {
  const actable = canActOnItem(item)
  return [
    [
      { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) }
    ],
    [
      { label: t('approvals.approveArrangement'), icon: 'i-lucide-check', disabled: !actable || actionKey.value === `work-${item.id}`, onSelect: () => approveWork(item) },
      { label: t('approvals.reject'), icon: 'i-lucide-x', disabled: !actable, onSelect: () => startReject(item, 'work') }
    ]
  ]
}

function overtimeCardMenu(item: OvertimeRecord) {
  const actable = canActOnItem(item)
  return [
    [
      { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) }
    ],
    [
      { label: t('approvals.approveOvertime'), icon: 'i-lucide-check', disabled: !actable || item.calculated_minutes <= 0, onSelect: () => approveOvertime(item) },
      { label: t('approvals.reject'), icon: 'i-lucide-x', disabled: !actable, onSelect: () => startReject(item, 'overtime') }
    ]
  ]
}
const leaveQueueData = useRetainedData(leaveQueue.data)
const workQueueData = useRetainedData(workQueue.data)
const overtimeQueueData = useRetainedData(overtimeQueue.data)
const totalWaiting = computed(() => (leaveQueueData.value?.total || 0) + (workQueueData.value?.total || 0) + (overtimeQueueData.value?.total || 0))
const activePending = computed(() => activeTab.value === 'leave' ? leaveQueue.pending.value : activeTab.value === 'work' ? workQueue.pending.value : overtimeQueue.pending.value)
const activeError = computed(() => activeTab.value === 'leave' ? leaveQueue.error.value : activeTab.value === 'work' ? workQueue.error.value : overtimeQueue.error.value)

function formatDate(value?: string | null) {
  if (!value) return t('approvals.unknownDate')
  const date = new Date(value.includes('T') ? value : `${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return t('approvals.unknownDate')
  return new Intl.DateTimeFormat(intlLocale.value, { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' }).format(date)
}
function dateRange(item: LeaveApplication) {
  const start = formatDate(item.from_date)
  return item.from_date === item.to_date ? start : `${start} – ${formatDate(item.to_date)}`
}
function requestError(error: unknown, fallback: string) {
  return (error as { data?: { statusMessage?: string } }).data?.statusMessage || fallback
}

async function approveLeave(item: LeaveApplication) {
  actionKey.value = `leave-${item.id}`
  try {
    const isCancellation = item.status === 'CANCELLATION_PENDING'
    await api.request(`leaves/${item.id}${isCancellation ? '/cancellation/approve' : '/approve'}`, { method: 'PATCH' })
    toast.add({
      title: isCancellation ? t('approvals.toasts.earlyReturnApproved') : t('approvals.toasts.leaveApproved'),
      description: isCancellation
        ? t('approvals.toasts.unusedLeaveRestored', { date: formatDate(item.cancellation_effective_date) })
        : t('approvals.toasts.employeeNotified', { name: item.employee_name || t('approvals.theEmployee') }),
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
    await leaveQueue.refresh()
  } catch (error) {
    toast.add({ title: t('approvals.toasts.approvalFailed'), description: requestError(error, t('common.tryAgainMoment')), color: 'error' })
  } finally {
    actionKey.value = ''
  }
}

async function approveWork(item: WorkArrangement) {
  actionKey.value = `work-${item.id}`
  try {
    await api.request(`work-arrangements/${item.id}/approve`, { method: 'PATCH' })
    toast.add({ title: t('approvals.toasts.workApproved'), color: 'success', icon: 'i-lucide-circle-check' })
    await workQueue.refresh()
  } catch (error) {
    toast.add({ title: t('approvals.toasts.approvalFailed'), description: requestError(error, t('common.tryAgainMoment')), color: 'error' })
  } finally {
    actionKey.value = ''
  }
}

async function approveOvertime(item: OvertimeRecord) {
  actionKey.value = `overtime-${item.id}`
  try {
    await api.request(`overtime/${item.id}/approve`, { method: 'PATCH', body: { approved_minutes: item.calculated_minutes } })
    toast.add({ title: t('approvals.toasts.overtimeApproved'), description: t('approvals.toasts.minutesApproved', { minutes: item.calculated_minutes }), color: 'success', icon: 'i-lucide-circle-check' })
    await overtimeQueue.refresh()
  } catch (error) {
    toast.add({ title: t('approvals.toasts.approvalFailed'), description: requestError(error, t('common.tryAgainMoment')), color: 'error' })
  } finally {
    actionKey.value = ''
  }
}

function startReject(item: LeaveApplication | WorkArrangement | OvertimeRecord, type: ApprovalTab) {
  rejectionReason.value = ''
  if (type === 'leave') leaveReject.value = item as LeaveApplication
  else if (type === 'work') workReject.value = item as WorkArrangement
  else overtimeReject.value = item as OvertimeRecord
}

function closeReject() {
  leaveReject.value = null
  workReject.value = null
  overtimeReject.value = null
  rejectionReason.value = ''
}

async function rejectRequest() {
  if (actionKey.value) return
  if (rejectionReason.value.trim().length < 3) return
  const type: ApprovalTab = leaveReject.value ? 'leave' : workReject.value ? 'work' : 'overtime'
  const item = leaveReject.value || workReject.value || overtimeReject.value
  if (!item) return
  actionKey.value = `${type}-${item.id}`
  try {
    const path = type === 'leave'
      ? `leaves/${item.id}${(item as LeaveApplication).status === 'CANCELLATION_PENDING' ? '/cancellation/reject' : '/reject'}`
      : type === 'work' ? `work-arrangements/${item.id}/reject` : `overtime/${item.id}/reject`
    const body = type === 'overtime'
      ? { remarks: rejectionReason.value.trim() }
      : { rejection_reason: rejectionReason.value.trim() }
    await api.request(path, { method: 'PATCH', body })
    toast.add({ title: type === 'leave' ? t('approvals.toasts.leaveRejected') : type === 'work' ? t('approvals.toasts.workRejected') : t('approvals.toasts.overtimeRejected'), color: 'neutral', icon: 'i-lucide-circle-x' })
    closeReject()
    await (type === 'leave' ? leaveQueue.refresh() : type === 'work' ? workQueue.refresh() : overtimeQueue.refresh())
  } catch (error) {
    toast.add({ title: t('approvals.toasts.rejectionFailed'), description: requestError(error, t('common.tryAgainMoment')), color: 'error' })
  } finally {
    actionKey.value = ''
  }
}
</script>

<template>
  <div class="people-page">
    <DataFeedback
      :pending="activePending"
      :error="activeError"
      :has-data="Boolean(activeTab === 'leave' ? leaveQueueData : activeTab === 'work' ? workQueueData : overtimeQueueData)"
    />
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ t('nav.approvals') }}
        </h1><p class="mt-2 max-w-2xl text-sm leading-6 text-muted">
          {{ t('approvals.subtitle') }}
        </p>
      </div>
      <UBadge
        color="warning"
        variant="soft"
        size="lg"
        :label="t('approvals.waitingBadge', { count: totalWaiting })"
      />
    </div>

    <div
      data-page-tabs
      class="mt-7 flex gap-2 overflow-x-auto border-b border-[var(--people-border)]"
    >
      <button
        v-if="canLeave"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === 'leave' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === 'leave'"
        @click="activeTab = 'leave'"
      >
        <UIcon name="i-lucide-calendar-days" />{{ t('nav.leave') }}<span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs">{{ leaveQueueData?.total || 0 }}</span>
      </button>
      <button
        v-if="canWork"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === 'work' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === 'work'"
        @click="activeTab = 'work'"
      >
        <UIcon name="i-lucide-briefcase-business" />{{ t('nav.workArrangements') }}<span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs">{{ workQueueData?.total || 0 }}</span>
      </button>
      <button
        v-if="canOvertime"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === 'overtime' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === 'overtime'"
        @click="activeTab = 'overtime'"
      >
        <UIcon name="i-lucide-timer" />{{ t('nav.overtime') }}<span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs">{{ overtimeQueueData?.total || 0 }}</span>
      </button>
    </div>

    <ListControls
      v-if="activeTab === 'leave'"
      v-model:search="leaveList.search.value"
      v-model:sort-by="leaveList.sortBy.value"
      v-model:sort-order="leaveList.sortOrder.value"
      :active="leaveList.active.value"
      :sorts="[{ label: t('common.submitted'), value: 'applied_at' }, { label: t('common.status'), value: 'status' }]"
      :label="t('approvals.filterLeaveAria')"
      :search-placeholder="t('reports.searchPlaceholder')"
      @clear="leaveList.clear"
    />
    <ListControls
      v-else-if="activeTab === 'work'"
      v-model:search="workList.search.value"
      v-model:sort-by="workList.sortBy.value"
      v-model:sort-order="workList.sortOrder.value"
      :active="workList.active.value"
      :sorts="[{ label: t('common.submitted'), value: 'created_at' }, { label: t('common.status'), value: 'status' }]"
      :label="t('approvals.filterWorkAria')"
      :search-placeholder="t('reports.searchPlaceholder')"
      @clear="workList.clear"
    />
    <ListControls
      v-else-if="activeTab === 'overtime'"
      v-model:search="overtimeList.search.value"
      v-model:sort-by="overtimeList.sortBy.value"
      v-model:sort-order="overtimeList.sortOrder.value"
      :active="overtimeList.active.value"
      :sorts="[{ label: t('overtime.attendanceDate'), value: 'attendance_date' }, { label: t('common.status'), value: 'status' }]"
      :label="t('approvals.filterOvertimeAria')"
      :search-placeholder="t('reports.searchPlaceholder')"
      @clear="overtimeList.clear"
    />

    <UAlert
      v-if="!canLeave && !canWork && !canOvertime"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-shield-alert"
      :title="t('approvals.noAccessTitle')"
      :description="t('approvals.noAccessDesc')"
    />
    <UAlert
      v-else-if="activeError"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('common.updatesLoadErrorTitle')"
      :description="t('approvals.loadErrorDesc')"
      :actions="[{ label: t('approvals.refreshApprovals'), onClick: () => activeTab === 'leave' ? leaveQueue.refresh() : activeTab === 'work' ? workQueue.refresh() : overtimeQueue.refresh() }]"
    />

    <div
      v-if="activePending && !(activeTab === 'leave' ? leaveQueueData : activeTab === 'work' ? workQueueData : overtimeQueueData)"
      class="mt-6 grid gap-4 xl:grid-cols-2"
    >
      <div
        v-for="index in 4"
        :key="index"
        class="people-card p-6"
      >
        <USkeleton class="h-5 w-40" /><USkeleton class="mt-4 h-24 w-full" /><USkeleton class="mt-5 h-10 w-full" />
      </div>
    </div>

    <div
      v-else-if="activeTab === 'leave' && leaveQueueData?.total"
      class="mt-6 grid gap-4 xl:grid-cols-2"
    >
      <article
        v-for="item in leaveQueueData?.items"
        :key="item.id"
        class="people-card overflow-hidden"
      >
        <div class="flex items-start gap-4 border-b border-[var(--people-border)] p-5 sm:p-6">
          <EmployeeAvatar
            :src="item.employee_photo_url"
            :name="item.employee_name || t('common.employeeFallback', { id: item.employee_id })"
            size="lg"
          /><div class="min-w-0 flex-1">
            <h3 class="break-words font-semibold">
              {{ item.employee_name || t('common.employeeFallback', { id: item.employee_id }) }}
            </h3><p class="mt-1 text-sm text-muted">
              {{ item.employee_code || t('common.employeeIdFallback', { id: item.employee_id }) }}
            </p>
            <div
              v-if="item.approval_summary"
              class="mt-2"
            >
              <ApprovalTrail :summary="item.approval_summary" />
            </div>
          </div>
          <div class="flex items-center gap-1.5">
            <StatusBadge :status="item.status" />
            <UDropdownMenu
              :items="leaveCardMenu(item)"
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
          </div>
        </div>
        <div class="p-5 sm:p-6">
          <div class="grid gap-3 rounded-2xl bg-[var(--people-forest)] p-4 sm:grid-cols-3">
            <div>
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('reports.columns.leaveType') }}
              </p><p class="mt-2 text-sm font-semibold">
                {{ item.leave_type_name || t('leaves.leaveFallback', { id: item.leave_type_id }) }}
              </p>
            </div><div>
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('common.dates') }}
              </p><p class="mt-2 text-sm font-semibold">
                {{ dateRange(item) }}
              </p>
            </div><div>
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('approvals.duration') }}
              </p><p class="mt-2 text-sm font-semibold">
                {{ item.days_count }} {{ t('reports.daysUnit') }}
              </p>
            </div>
          </div><div class="mt-4">
            <p class="text-xs font-semibold uppercase tracking-wide text-muted">
              {{ item.status === 'CANCELLATION_PENDING' ? t('leaves.earlyReturnReasonLabel') : t('approvals.employeeReason') }}
            </p><p class="mt-2 text-sm leading-6">
              {{ item.status === 'CANCELLATION_PENDING' ? item.cancellation_reason : (item.reason || t('approvals.noReasonProvided')) }}
            </p>
            <p
              v-if="item.status === 'CANCELLATION_PENDING'"
              class="mt-2 text-sm text-muted"
            >
              {{ t('approvals.earlyReturnNote', { date: formatDate(item.cancellation_effective_date) }) }}
            </p>
          </div><div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <UTooltip
              v-if="canRejectLeave"
              :text="!canActOnItem(item) ? t('workflow.waitingOtherStep', { step: item.approval_summary?.current_step_label || '' }) : ''"
            >
              <UButton
                color="neutral"
                variant="soft"
                icon="i-lucide-x"
                :disabled="!canActOnItem(item)"
                @click="startReject(item, 'leave')"
              >
                {{ t('approvals.reject') }}
              </UButton>
            </UTooltip>
            <UTooltip :text="!canActOnItem(item) ? t('workflow.waitingOtherStep', { step: item.approval_summary?.current_step_label || '' }) : ''">
              <UButton
                icon="i-lucide-check"
                :loading="actionKey === `leave-${item.id}`"
                :disabled="!canActOnItem(item) || actionKey === `leave-${item.id}`"
                @click="approveLeave(item)"
              >
                {{ item.status === 'CANCELLATION_PENDING' ? t('approvals.approveEarlyReturn') : t('approvals.approveLeave') }}
              </UButton>
            </UTooltip>
          </div>
        </div>
      </article>
    </div>

    <div
      v-else-if="activeTab === 'work' && workQueueData?.total"
      class="mt-6 grid gap-4 xl:grid-cols-2"
    >
      <article
        v-for="item in workQueueData?.items"
        :key="item.id"
        class="people-card overflow-hidden"
      >
        <div class="flex items-start gap-4 border-b border-[var(--people-border)] p-5 sm:p-6">
          <EmployeeAvatar
            :src="item.employee_photo_url"
            :name="item.employee_name || t('common.employeeFallback', { id: item.employee_id })"
            size="lg"
          />
          <div class="min-w-0 flex-1">
            <h3 class="font-semibold">
              {{ item.employee_name || t('common.employeeFallback', { id: item.employee_id }) }}
            </h3><p class="mt-1 text-sm text-muted">
              {{ t(`workArrangements.types.${item.arrangement_type}.label`) }}
            </p>
            <div
              v-if="item.approval_summary"
              class="mt-2"
            >
              <ApprovalTrail :summary="item.approval_summary" />
            </div>
          </div>
          <div class="flex items-center gap-1.5">
            <StatusBadge :status="item.status" />
            <UDropdownMenu
              :items="workCardMenu(item)"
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
          </div>
        </div>
        <div class="p-5 sm:p-6">
          <div class="grid gap-3 rounded-2xl bg-muted/5 p-4 sm:grid-cols-2">
            <div>
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('common.dates') }}
              </p><p class="mt-2 text-sm font-semibold">
                {{ formatDate(item.from_date) }}<span v-if="item.to_date !== item.from_date"> – {{ formatDate(item.to_date) }}</span>
              </p>
            </div><div v-if="item.destination_location">
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('approvals.destination') }}
              </p><p class="mt-2 text-sm font-semibold">
                {{ item.destination_location }}
              </p>
            </div>
          </div>
          <div class="mt-4">
            <p class="text-xs font-semibold uppercase tracking-wide text-muted">
              {{ t('approvals.employeeReason') }}
            </p><p class="mt-2 text-sm leading-6">
              {{ item.reason }}
            </p>
          </div>
          <div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <UTooltip :text="!canActOnItem(item) ? t('workflow.waitingOtherStep', { step: item.approval_summary?.current_step_label || '' }) : ''">
              <UButton
                color="neutral"
                variant="soft"
                icon="i-lucide-x"
                :disabled="!canActOnItem(item)"
                @click="startReject(item, 'work')"
              >
                {{ t('approvals.reject') }}
              </UButton>
            </UTooltip>
            <UTooltip :text="!canActOnItem(item) ? t('workflow.waitingOtherStep', { step: item.approval_summary?.current_step_label || '' }) : ''">
              <UButton
                icon="i-lucide-check"
                :loading="actionKey === `work-${item.id}`"
                :disabled="!canActOnItem(item) || actionKey === `work-${item.id}`"
                @click="approveWork(item)"
              >
                {{ t('approvals.approveArrangement') }}
              </UButton>
            </UTooltip>
          </div>
        </div>
      </article>
    </div>

    <section
      v-else-if="activeTab === 'overtime' && overtimeQueueData?.items.length"
      class="mt-6 grid gap-4 xl:grid-cols-2"
    >
      <article
        v-for="item in overtimeQueueData.items"
        :key="item.id"
        class="people-card overflow-hidden"
      >
        <div class="flex items-start gap-4 border-b border-[var(--people-border)] p-5 sm:p-6">
          <EmployeeAvatar
            :src="item.employee_photo_url"
            :name="item.employee_name || t('common.employeeFallback', { id: item.employee_id })"
            size="lg"
          />
          <div class="min-w-0 flex-1">
            <h3 class="font-semibold">
              {{ item.employee_name || t('common.employeeFallback', { id: item.employee_id }) }}
            </h3>
            <p class="mt-1 text-sm text-muted">
              {{ item.employee_code }} · {{ item.attendance_date }}
            </p>
            <div
              v-if="item.approval_summary"
              class="mt-2"
            >
              <ApprovalTrail :summary="item.approval_summary" />
            </div>
          </div>
          <div class="flex items-center gap-1.5">
            <StatusBadge :status="item.status" />
            <UDropdownMenu
              :items="overtimeCardMenu(item)"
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
          </div>
        </div>
        <div class="p-5 sm:p-6">
          <div class="grid gap-3 rounded-2xl bg-muted/5 p-4 sm:grid-cols-2">
            <div>
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('approvals.calculatedOvertime') }}
              </p>
              <p class="mt-2 text-sm font-semibold">
                {{ t('approvals.minutesCount', { count: item.calculated_minutes }) }}
              </p>
            </div>
            <div v-if="item.overtime_start || item.overtime_end">
              <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                {{ t('approvals.timeWindow') }}
              </p>
              <p class="mt-2 text-sm font-semibold">
                {{ item.overtime_start || '—' }} – {{ item.overtime_end || '—' }}
              </p>
            </div>
          </div>
          <div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <UTooltip :text="!canActOnItem(item) ? t('workflow.waitingOtherStep', { step: item.approval_summary?.current_step_label || '' }) : ''">
              <UButton
                color="neutral"
                variant="soft"
                icon="i-lucide-x"
                :disabled="!canActOnItem(item)"
                @click="startReject(item, 'overtime')"
              >
                {{ t('approvals.reject') }}
              </UButton>
            </UTooltip>
            <UTooltip :text="!canActOnItem(item) ? t('workflow.waitingOtherStep', { step: item.approval_summary?.current_step_label || '' }) : ''">
              <UButton
                icon="i-lucide-check"
                :loading="actionKey === `overtime-${item.id}`"
                :disabled="!canActOnItem(item) || item.calculated_minutes <= 0"
                @click="approveOvertime(item)"
              >
                {{ item.calculated_minutes > 0 ? t('approvals.approveMinutes', { count: item.calculated_minutes }) : t('approvals.noMinutesToApprove') }}
              </UButton>
            </UTooltip>
          </div>
        </div>
      </article>
    </section>

    <div
      v-else-if="!activeError && (canLeave || canWork || canOvertime)"
      class="people-card mt-6 flex flex-col items-center px-6 py-16 text-center"
    >
      <span class="grid size-14 place-items-center rounded-2xl bg-[var(--people-mint)]"><UIcon
        name="i-lucide-circle-check-big"
        class="size-7"
      /></span><h3 class="mt-5 text-lg font-semibold">
        {{ t('approvals.allReviewedTitle') }}
      </h3><p class="mt-2 max-w-sm text-sm leading-6 text-muted">
        {{ t('approvals.allReviewedDesc', { tab: t(`approvals.tabTargets.${activeTab}`) }) }}
      </p>
    </div>

    <UModal
      :open="!!(leaveReject || workReject || overtimeReject)"
      :title="t('approvals.rejectModal.title')"
      :description="t('approvals.rejectModal.description')"
      @update:open="value => { if (!value) closeReject() }"
    >
      <template #body>
        <section class="w-full space-y-4">
          <div class="flex items-start justify-between gap-4">
            <div>
              <p class="text-sm font-semibold text-rose-600">
                {{ leaveReject ? t('approvals.rejectModal.leaveLabel') : workReject ? t('approvals.rejectModal.workLabel') : t('approvals.rejectModal.overtimeLabel') }}
              </p><h3 class="mt-1 text-xl font-semibold">
                {{ t('approvals.rejectModal.addReasonTitle') }}
              </h3>
            </div><UButton
              icon="i-lucide-x"
              color="neutral"
              variant="ghost"
              :aria-label="t('common.close')"
              @click="closeReject"
            />
          </div><p class="mt-4 text-sm leading-6 text-muted">
            {{ t('approvals.rejectModal.employeeSeesNote') }}
          </p><UFormField
            class="mt-5"
            :label="t('approvals.rejectModal.reasonLabel')"
            :error="rejectionReason && rejectionReason.trim().length < 3 ? t('leaves.minReasonChars') : undefined"
            required
          >
            <UTextarea
              v-model="rejectionReason"
              class="w-full"
              :rows="4"
              :placeholder="t('approvals.rejectModal.placeholder')"
              autofocus
            />
          </UFormField><div class="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <UButton
              color="neutral"
              variant="soft"
              @click="closeReject"
            >
              {{ t('common.cancel') }}
            </UButton><UButton
              color="error"
              icon="i-lucide-circle-x"
              :loading="Boolean(actionKey)"
              :disabled="Boolean(actionKey) || rejectionReason.trim().length < 3"
              @click="rejectRequest"
            >
              {{ t('approvals.rejectModal.submitButton') }}
            </UButton>
          </div>
        </section>
      </template>
    </UModal>
    <ListPagination
      v-if="activeTab === 'leave' && leaveQueueData"
      v-model:page="leaveList.page.value"
      v-model:page-size="leaveList.pageSize.value"
      :total="leaveQueueData?.total || 0"
      :total-pages="leaveQueueData?.total_pages"
      :loading="leaveQueue.pending.value"
    />
    <ListPagination
      v-if="activeTab === 'work' && workQueueData"
      v-model:page="workList.page.value"
      v-model:page-size="workList.pageSize.value"
      :total="workQueueData?.total || 0"
      :total-pages="workQueueData?.total_pages"
      :loading="workQueue.pending.value"
    />
    <ListPagination
      v-if="activeTab === 'overtime' && overtimeQueueData"
      v-model:page="overtimeList.page.value"
      v-model:page-size="overtimeList.pageSize.value"
      :total="overtimeQueueData?.total || 0"
      :total-pages="overtimeQueueData?.total_pages"
      :loading="overtimeQueue.pending.value"
    />
  </div>
</template>
