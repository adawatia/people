<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { LeaveApplication } from '#shared/types/leave'
import type { WorkArrangement } from '#shared/types/work-arrangement'
import type { OvertimePage, OvertimeRecord } from '#shared/types/overtime'
import type { PendingApprovalCounts } from '#shared/types/approval-flow'

type ApprovalTab = 'leave' | 'work' | 'overtime'

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.approvals') })
const api = useHrmsApi()
const auth = useAuth()
const toast = useToast()
const { intlLocale } = useFormatting()
const assignedCounts = ref<PendingApprovalCounts>({ total: 0, leave: 0, work_arrangement: 0, overtime: 0 })
function refreshAssignedCounts() {
  api.request<PendingApprovalCounts>('approval-flows/my-pending-counts')
    .then((counts) => { assignedCounts.value = counts })
    .catch(() => {})
}
onMounted(() => {
  refreshAssignedCounts()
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
  if (activeTab.value === 'overtime' && !canOvertime.value && (canLeave.value || canWork.value)) {
    activeTab.value = canLeave.value ? 'leave' : 'work'
  }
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
        label: item.status === 'CANCELLATION_PENDING' ? 'Approve early return' : 'Approve leave',
        icon: 'i-lucide-check',
        disabled: !actable || actionKey.value === `leave-${item.id}`,
        onSelect: () => approveLeave(item)
      },
      ...(canRejectLeave.value
        ? [{
            label: 'Reject',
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
      { label: 'Approve arrangement', icon: 'i-lucide-check', disabled: !actable || actionKey.value === `work-${item.id}`, onSelect: () => approveWork(item) },
      { label: 'Reject', icon: 'i-lucide-x', disabled: !actable, onSelect: () => startReject(item, 'work') }
    ]
  ]
}

function overtimeCardMenu(item: OvertimeRecord) {
  const actable = canActOnItem(item)
  const busy = actionKey.value === `overtime-${item.id}`
  return [
    [
      { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) }
    ],
    [
      { label: 'Approve overtime', icon: 'i-lucide-check', disabled: busy || !actable || item.calculated_minutes <= 0, onSelect: () => approveOvertime(item) },
      { label: 'Reject', icon: 'i-lucide-x', disabled: busy || !actable, onSelect: () => startReject(item, 'overtime') }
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
  if (!value) return 'Unknown date'
  const date = new Date(value.includes('T') ? value : `${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return 'Unknown date'
  return new Intl.DateTimeFormat(intlLocale.value, { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' }).format(date)
}
function dateRange(item: LeaveApplication) {
  const start = formatDate(item.from_date)
  return item.from_date === item.to_date ? start : `${start} – ${formatDate(item.to_date)}`
}
function requestError(error: unknown, fallback: string) {
  return extractApiError(error, fallback)
}

async function approveLeave(item: LeaveApplication) {
  if (actionKey.value) return
  actionKey.value = `leave-${item.id}`
  try {
    const isCancellation = item.status === 'CANCELLATION_PENDING'
    await api.request(`leaves/${item.id}${isCancellation ? '/cancellation/approve' : '/approve'}`, { method: 'PATCH' })
    toast.add({
      title: isCancellation ? 'Early return approved' : 'Leave approved',
      description: isCancellation
        ? `Only unused leave from ${formatDate(item.cancellation_effective_date)} has been restored.`
        : `${item.employee_name || 'The employee'} has been notified.`,
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
    await leaveQueue.refresh()
    refreshAssignedCounts()
  } catch (error) {
    toast.add({ title: 'Approval failed', description: requestError(error, 'Please try again.'), color: 'error' })
  } finally {
    actionKey.value = ''
  }
}

async function approveWork(item: WorkArrangement) {
  if (actionKey.value) return
  actionKey.value = `work-${item.id}`
  try {
    await api.request(`work-arrangements/${item.id}/approve`, { method: 'PATCH' })
    toast.add({ title: 'Work arrangement approved', color: 'success', icon: 'i-lucide-circle-check' })
    await workQueue.refresh()
    refreshAssignedCounts()
  } catch (error) {
    toast.add({ title: 'Approval failed', description: requestError(error, 'Please try again.'), color: 'error' })
  } finally {
    actionKey.value = ''
  }
}

async function approveOvertime(item: OvertimeRecord) {
  if (actionKey.value) return
  actionKey.value = `overtime-${item.id}`
  try {
    await api.request(`overtime/${item.id}/approve`, { method: 'PATCH', body: { approved_minutes: item.calculated_minutes } })
    toast.add({ title: 'Overtime approved', description: `${item.calculated_minutes} minutes approved.`, color: 'success', icon: 'i-lucide-circle-check' })
    await overtimeQueue.refresh()
    refreshAssignedCounts()
  } catch (error) {
    toast.add({ title: 'Approval failed', description: requestError(error, 'Please try again.'), color: 'error' })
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
    toast.add({ title: type === 'leave' ? 'Leave rejected' : type === 'work' ? 'Work arrangement rejected' : 'Overtime rejected', color: 'neutral', icon: 'i-lucide-circle-x' })
    closeReject()
    await (type === 'leave' ? leaveQueue.refresh() : type === 'work' ? workQueue.refresh() : overtimeQueue.refresh())
    refreshAssignedCounts()
  } catch (error) {
    toast.add({ title: 'Rejection failed', description: requestError(error, 'Please try again.'), color: 'error' })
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
          Approvals
        </h1><p class="mt-2 max-w-2xl text-sm leading-6 text-muted">
          Review team requests with the context needed to make a confident decision.
        </p>
      </div>
      <UBadge
        class="self-start sm:self-auto"
        color="warning"
        variant="soft"
        size="lg"
        :label="`${totalWaiting} waiting`"
      />
    </div>

    <div
      data-page-tabs
      data-page-tabs-mobile-select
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
        <UIcon name="i-lucide-calendar-days" />Leave<span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs">{{ leaveQueueData?.total || 0 }}</span>
      </button>
      <button
        v-if="canWork"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === 'work' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === 'work'"
        @click="activeTab = 'work'"
      >
        <UIcon name="i-lucide-briefcase-business" />Work arrangements<span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs">{{ workQueueData?.total || 0 }}</span>
      </button>
      <button
        v-if="canOvertime"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === 'overtime' ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === 'overtime'"
        @click="activeTab = 'overtime'"
      >
        <UIcon name="i-lucide-timer" />Overtime<span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs">{{ overtimeQueueData?.total || 0 }}</span>
      </button>
    </div>
    <label class="mobile-tab-select">
      <span class="sr-only">Approval category</span>
      <select
        :value="activeTab"
        @change="activeTab = ($event.target as HTMLSelectElement).value as ApprovalTab"
      >
        <option
          v-if="canLeave"
          value="leave"
        >Leave ({{ leaveQueueData?.total || 0 }})</option>
        <option
          v-if="canWork"
          value="work"
        >Work arrangements ({{ workQueueData?.total || 0 }})</option>
        <option
          v-if="canOvertime"
          value="overtime"
        >Overtime ({{ overtimeQueueData?.total || 0 }})</option>
      </select>
    </label>

    <ListControls
      v-if="activeTab === 'leave'"
      v-model:search="leaveList.search.value"
      v-model:sort-by="leaveList.sortBy.value"
      v-model:sort-order="leaveList.sortOrder.value"
      :active="leaveList.active.value"
      :sorts="[{ label: 'Submitted', value: 'applied_at' }, { label: 'Status', value: 'status' }]"
      label="Filter leave approvals"
      search-placeholder="Search name or code"
      @clear="leaveList.clear"
    />
    <ListControls
      v-else-if="activeTab === 'work'"
      v-model:search="workList.search.value"
      v-model:sort-by="workList.sortBy.value"
      v-model:sort-order="workList.sortOrder.value"
      :active="workList.active.value"
      :sorts="[{ label: 'Submitted', value: 'created_at' }, { label: 'Status', value: 'status' }]"
      label="Filter work arrangement approvals"
      search-placeholder="Search name or code"
      @clear="workList.clear"
    />
    <ListControls
      v-else-if="activeTab === 'overtime'"
      v-model:search="overtimeList.search.value"
      v-model:sort-by="overtimeList.sortBy.value"
      v-model:sort-order="overtimeList.sortOrder.value"
      :active="overtimeList.active.value"
      :sorts="[{ label: 'Attendance date', value: 'attendance_date' }, { label: 'Status', value: 'status' }]"
      label="Filter overtime approvals"
      search-placeholder="Search name or code"
      @clear="overtimeList.clear"
    />

    <UAlert
      v-if="!canLeave && !canWork && !canOvertime"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-shield-alert"
      title="Approval access is not assigned"
      description="Ask an administrator to assign an approval permission and scope."
    />
    <UAlert
      v-else-if="activeError"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      title="Updates could not be loaded"
      description="We couldn’t refresh pending requests right now. Please try again in a moment."
      :actions="[{ label: 'Refresh approvals', onClick: () => activeTab === 'leave' ? leaveQueue.refresh() : activeTab === 'work' ? workQueue.refresh() : overtimeQueue.refresh() }]"
    />

    <ListSkeleton
      v-if="activePending && !(activeTab === 'leave' ? leaveQueueData : activeTab === 'work' ? workQueueData : overtimeQueueData)"
      variant="cards"
      :count="4"
    />

    <div
      v-else-if="activeTab === 'leave' && leaveQueueData?.total"
      class="mt-6 grid gap-4 xl:grid-cols-2"
      :class="{ 'people-refetching': activePending }"
    >
      <ApprovalsLeaveCard
        v-for="item in leaveQueueData?.items"
        :key="item.id"
        :item="item"
        :can-act="canActOnItem(item)"
        :can-reject="canRejectLeave"
        :busy="actionKey === `leave-${item.id}`"
        :menu-items="leaveCardMenu(item)"
        :date-range-text="dateRange(item)"
        :cancellation-date-text="formatDate(item.cancellation_effective_date)"
        @approve="approveLeave"
        @reject="target => startReject(target, 'leave')"
      />
    </div>

    <div
      v-else-if="activeTab === 'work' && workQueueData?.total"
      class="mt-6 grid gap-4 xl:grid-cols-2"
      :class="{ 'people-refetching': activePending }"
    >
      <ApprovalsWorkArrangementCard
        v-for="item in workQueueData?.items"
        :key="item.id"
        :item="item"
        :can-act="canActOnItem(item)"
        :busy="actionKey === `work-${item.id}`"
        :menu-items="workCardMenu(item)"
        :from-date-text="formatDate(item.from_date)"
        :to-date-text="formatDate(item.to_date)"
        @approve="approveWork"
        @reject="target => startReject(target, 'work')"
      />
    </div>

    <section
      v-else-if="activeTab === 'overtime' && overtimeQueueData?.items.length"
      class="mt-6 grid gap-4 xl:grid-cols-2"
      :class="{ 'people-refetching': activePending }"
    >
      <ApprovalsOvertimeCard
        v-for="item in overtimeQueueData.items"
        :key="item.id"
        :item="item"
        :can-act="canActOnItem(item)"
        :busy="actionKey === `overtime-${item.id}`"
        :menu-items="overtimeCardMenu(item)"
        @approve="approveOvertime"
        @reject="target => startReject(target, 'overtime')"
      />
    </section>

    <div
      v-else-if="!activeError && (canLeave || canWork || canOvertime)"
      class="people-card workforce-panel mt-6 flex flex-col items-center px-6 py-16 text-center"
    >
      <span class="grid size-14 place-items-center rounded-2xl bg-[var(--people-mint)]"><UIcon
        name="i-lucide-circle-check-big"
        class="size-7"
      /></span><h3 class="mt-5 text-lg font-semibold">
        Everything is reviewed
      </h3><p class="mt-2 max-w-sm text-sm leading-6 text-muted">
        There are no {{ activeTab }} requests waiting for your action.
      </p>
    </div>

    <ApprovalsRejectModal
      v-model:reason="rejectionReason"
      :open="!!(leaveReject || workReject || overtimeReject)"
      :request-label="leaveReject ? 'leave request' : workReject ? 'work arrangement' : 'overtime request'"
      :busy="Boolean(actionKey)"
      @close="closeReject"
      @confirm="rejectRequest"
    />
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
