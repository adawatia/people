<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { LeaveApplication, LeaveBalance, LeaveType } from '#shared/types/leave'

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.leave') })
const auth = useAuth()
const workspace = useWorkspace()
const api = useHrmsApi()
const toast = useToast()
const { copyText } = useClipboardToast()

function copyLeaveId(id: number) {
  void copyText(id, `Copied request #${id}`)
}
const employeeId = computed(() => auth.user.value?.employee_id)
const managementMode = computed(() => workspace.current.value === 'TEAM' || workspace.current.value === 'HR')
const applyOpen = ref(false)
const submitting = ref(false)
const cancellingId = ref<number | null>(null)
const list = useListState({ status: 'ALL', sort_order: 'desc' }, '', { sortable: ['applied_at', 'status'] })
const filter = list.field('status')
const dates = useListDateRange(list)
const today = localDateKey()
const form = reactive({ leave_type_id: 0, from_date: today, to_date: today, half_day: false, reason: '' })

const { data: rawData, pending, error, refresh } = await useAsyncData('my-leave', async (_app, { signal }) => {
  if (!managementMode.value && !employeeId.value) return null
  const balanceRequest = !managementMode.value && employeeId.value
    ? api.request<LeaveBalance[]>(`leaves/balance/employee/${employeeId.value}`)
    : Promise.resolve([])
  const applicationsRequest = api.request<PaginatedResponse<LeaveApplication>>('leaves/', {
    signal, query: { ...list.query.value, ...dates.query.value, status: filter.value === 'ALL' ? undefined : filter.value, employee_id: managementMode.value ? undefined : employeeId.value }
  })
  const typesRequest = api.request<PaginatedResponse<LeaveType>>('leaves/types', { query: { is_active: true } })
  const [balances, applications, types] = await Promise.all([balanceRequest, applicationsRequest, typesRequest])
  return { balances, applications, types: types.items }
}, { watch: [employeeId, managementMode, list.query, dates.query, filter] })
const data = useRetainedData(rawData)

const filteredApplications = computed(() => data.value?.applications.items || [])
function displayPending(balance: LeaveBalance) {
  return balance.pending
}
function displayAvailable(balance: LeaveBalance) {
  return balance.available
}
const selectedBalance = computed(() => data.value?.balances.find(item => item.leave_type_id === form.leave_type_id))
const estimatedDays = computed(() => {
  const from = new Date(`${form.from_date}T00:00:00`)
  if (Number.isNaN(from.getTime())) return 0
  if (form.half_day) return 0.5
  const to = new Date(`${form.to_date}T00:00:00`)
  if (Number.isNaN(to.getTime()) || to < from) return 0
  return Math.floor((to.getTime() - from.getTime()) / 86400000) + 1
})
const formValid = computed(() => form.leave_type_id > 0 && estimatedDays.value > 0 && form.reason.trim().length >= 3)

watch(managementMode, () => {
  applyOpen.value = false
  filter.value = 'ALL'
})

function openApplication() {
  const currentToday = localDateKey()
  const first = data.value?.balances.find(item => item.available > 0) || data.value?.balances[0]
  form.leave_type_id = first?.leave_type_id || data.value?.types[0]?.id || 0
  form.from_date = currentToday
  form.to_date = currentToday
  form.half_day = false
  form.reason = ''
  applyOpen.value = true
}

function statusConfig(status?: string | null) {
  const values: Record<string, { color: 'warning' | 'success' | 'error' | 'neutral', icon: string }> = {
    PENDING: { color: 'warning', icon: 'i-lucide-clock-3' },
    CANCELLATION_PENDING: { color: 'warning', icon: 'i-lucide-rotate-ccw' },
    APPROVED: { color: 'success', icon: 'i-lucide-circle-check' },
    REJECTED: { color: 'error', icon: 'i-lucide-circle-x' },
    CANCELLED: { color: 'neutral', icon: 'i-lucide-ban' }
  }
  return values[status?.toUpperCase() || ''] || values.CANCELLED!
}

function formatDate(value?: string | null) {
  if (!value) return '—'
  const date = new Date(value.includes('T') ? value : `${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}

async function submitApplication() {
  if (submitting.value) return
  if (!employeeId.value || !formValid.value) return
  submitting.value = true
  try {
    await api.request<LeaveApplication>('leaves/', {
      method: 'POST',
      body: {
        employee_id: employeeId.value,
        leave_type_id: form.leave_type_id,
        from_date: form.from_date,
        to_date: form.half_day ? form.from_date : form.to_date,
        half_day: form.half_day,
        half_day_date: form.half_day ? form.from_date : null,
        reason: form.reason.trim()
      }
    })
    applyOpen.value = false
    toast.add({ title: 'Leave request submitted', description: 'You can track its status here.', color: 'success', icon: 'i-lucide-circle-check' })
    await refresh()
  } catch (submitError) {
    const candidate = submitError as { data?: { statusMessage?: string } }
    toast.add({ title: 'Could not submit leave', description: candidate.data?.statusMessage || 'Check the selected dates and your balance.', color: 'error' })
  } finally {
    submitting.value = false
  }
}

const cancelTarget = ref<LeaveApplication | null>(null)
const cancelReason = ref('')
function cancelApplication(application: LeaveApplication) {
  cancelReason.value = ''
  cancelTarget.value = application
}
async function confirmCancellation() {
  const application = cancelTarget.value
  if (!application) return
  const currentToday = localDateKey()
  const leaveHasStarted = application.status === 'APPROVED' && application.from_date <= currentToday && currentToday <= application.to_date
  let body: { effective_date?: string, reason?: string } | undefined
  if (leaveHasStarted) {
    if (cancelReason.value.trim().length < 3) return
    body = { effective_date: currentToday, reason: cancelReason.value.trim() }
  }
  cancellingId.value = application.id
  try {
    await api.request(`leaves/${application.id}/cancel`, { method: 'PATCH', body })
    toast.add({
      title: leaveHasStarted ? 'Early-return request submitted' : 'Leave request cancelled',
      description: leaveHasStarted ? 'Your approver must confirm the unused leave days.' : undefined,
      color: 'neutral',
      icon: leaveHasStarted ? 'i-lucide-clock-3' : 'i-lucide-ban'
    })
    cancelTarget.value = null
    await refresh()
  } catch (cancelError) {
    const candidate = cancelError as { data?: { statusMessage?: string } }
    toast.add({ title: 'Could not cancel request', description: candidate.data?.statusMessage || 'Please try again.', color: 'error' })
  } finally {
    cancellingId.value = null
  }
}
</script>

<template>
  <div class="people-page">
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(data)"
    />
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ managementMode ? 'Leave requests' : 'Leave' }}
        </h1><p class="mt-2 max-w-2xl text-sm leading-6 text-muted">
          {{ managementMode ? 'Review leave requests visible within your assigned scope.' : 'See your available balance, request time off, and follow every approval.' }}
        </p>
      </div>
      <UButton
        v-if="!managementMode"
        size="lg"
        icon="i-lucide-plus"
        :disabled="!employeeId || !data?.types.length"
        @click="openApplication"
      >
        Request leave
      </UButton>
    </div>

    <UAlert
      v-if="!managementMode && !employeeId"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-user-round-x"
      title="No employee profile is linked"
      description="Ask your HR365° administrator to link this account before requesting leave."
    />
    <UAlert
      v-if="error"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      title="Updates could not be loaded"
      description="We couldn’t refresh your leave details just now. Your requests are safe — please try again in a moment."
      :actions="[{ label: 'Refresh leave board', onClick: () => refresh() }]"
    />

    <template v-if="employeeId && !managementMode">
      <section class="mt-7">
        <div class="mb-4 flex items-center justify-between">
          <div>
            <h3 class="font-semibold">
              Your balances
            </h3><p class="mt-1 text-sm text-muted">
              Available days in the current leave period
            </p>
          </div>
        </div>
        <div
          data-leave-balances
          class="grid sm:grid-cols-2 xl:grid-cols-4"
        >
          <template v-if="pending && !data">
            <div
              v-for="index in 4"
              :key="index"
              class="people-card workforce-panel p-5"
            >
              <USkeleton class="h-4 w-28" /><USkeleton class="mt-5 h-10 w-20" /><USkeleton class="mt-5 h-2 w-full" />
            </div>
          </template>
          <article
            v-for="balance in data?.balances"
            v-else
            :key="balance.leave_type_id"
            class="people-card workforce-panel p-5 mobile-record"
          >
            <div class="flex items-start justify-between">
              <div>
                <p class="font-semibold">
                  {{ balance.leave_type_name }}
                </p><p class="mt-1 text-xs font-semibold uppercase tracking-wide text-muted">
                  {{ balance.leave_type_code }}
                </p>
              </div><span
                class="grid size-10 place-items-center rounded-xl"
                :style="{ background: 'var(--people-forest)', color: 'var(--people-forest-ink)' }"
              ><UIcon
                name="i-lucide-calendar-heart"
                class="size-5"
              /></span>
            </div>
            <div class="mt-5 flex items-end gap-2">
              <span class="text-3xl font-semibold tabular-nums">{{ displayAvailable(balance) }}</span><span class="pb-1 text-sm text-muted">days available</span>
            </div>
            <div class="mt-4 h-2 overflow-hidden rounded-full bg-muted/10">
              <div
                class="h-full rounded-full bg-primary transition-all"
                :style="{ width: `${Math.min(100, balance.allocated ? (displayAvailable(balance) / balance.allocated) * 100 : 0)}%` }"
              />
            </div>
            <div class="mt-3 flex justify-between text-xs text-muted">
              <span>{{ balance.used }} used</span><span>{{ displayPending(balance) }} pending</span><span>{{ balance.allocated }} allocated</span>
            </div>
          </article>
        </div>
        <div
          v-if="!pending && data && !data.balances.length"
          class="people-card workforce-panel mt-4 flex flex-col items-center p-8 text-center"
        >
          <span
            class="grid size-12 place-items-center rounded-2xl bg-[var(--people-forest)] text-primary"
          >
            <UIcon
              name="i-lucide-sparkles"
              class="size-6"
            />
          </span>
          <h4 class="mt-4 font-semibold">
            Your leave balance is on its way
          </h4>
          <p class="mt-1 max-w-md text-sm leading-6 text-muted">
            We’re waiting for this year’s balance from your HR365° system. Once it arrives, it will appear here automatically.
          </p>
        </div>
      </section>

      <section class="people-card workforce-panel mt-7 overflow-hidden">
        <div class="flex flex-col gap-4 border-b border-[var(--people-border)] p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h3 class="font-semibold">
              Leave history
            </h3><p class="mt-1 text-sm text-muted">
              Your recent requests and decisions
            </p>
          </div>
        </div>

        <ListControls
          v-model:search="list.search.value"
          inset
          :active="list.active.value"
          :active-count="list.activeCount.value"
          search-placeholder="Search employee name or code"
          search-placeholder-mobile="Search leave"
          @clear="list.clear"
        >
          <ListDateRange
            :from="dates.from.value"
            :to="dates.to.value"
            @apply="dates.apply"
          />
          <template #quick>
            <UButton
              v-for="option in ['ALL', 'PENDING', 'APPROVED', 'REJECTED']"
              :key="option"
              size="sm"
              :variant="filter === option ? 'soft' : 'ghost'"
              :color="filter === option ? 'primary' : 'neutral'"
              :aria-pressed="filter === option"
              @click="filter = option"
            >
              {{ option === 'ALL' ? 'All statuses' : option.charAt(0) + option.slice(1).toLowerCase() }}
            </UButton>
          </template>
        </ListControls>

        <div
          class="hidden overflow-x-auto md:block"
          :class="{ 'people-refetching': pending }"
          tabindex="0"
          aria-label="Scrollable comparison table"
        >
          <table class="w-full min-w-[760px] text-left text-sm">
            <thead class="bg-muted/5 text-xs uppercase tracking-wide text-muted">
              <tr>
                <th class="px-6 py-3 font-semibold">
                  Leave type
                </th><th class="px-4 py-3 font-semibold">
                  Dates
                </th><th class="px-4 py-3 font-semibold">
                  Days
                </th><th class="px-4 py-3 font-semibold">
                  Status
                </th><th class="px-4 py-3 font-semibold">
                  Reason
                </th><th class="px-6 py-3 text-right font-semibold">
                  Action
                </th>
              </tr>
            </thead><tbody class="divide-y divide-[var(--people-border)]">
              <tr
                v-for="application in filteredApplications"
                :key="application.id"
              >
                <td class="px-6 py-4 font-semibold">
                  {{ application.leave_type_name || `Leave #${application.leave_type_id}` }}
                </td><td class="px-4 py-4 tabular-nums">
                  {{ formatDate(application.from_date) }}<span v-if="application.to_date !== application.from_date"> – {{ formatDate(application.to_date) }}</span>
                </td><td class="px-4 py-4 tabular-nums">
                  {{ application.days_count }}
                </td><td class="px-4 py-4">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <StatusBadge :status="application.status" />
                    <ApprovalTrail :summary="application.approval_summary" />
                  </div>
                </td><td class="max-w-64 break-words px-4 py-4 text-muted">
                  <UTooltip
                    v-if="application.reason"
                    :text="application.reason"
                  >
                    <span class="line-clamp-2">{{ application.reason }}</span>
                  </UTooltip>
                  <span v-else>—</span>
                </td><td class="px-6 py-4 text-right">
                  <UDropdownMenu
                    :items="[
                      ...(application.status === 'PENDING' || (application.status === 'APPROVED' && application.to_date >= today)
                        ? [[{
                          label: application.status === 'APPROVED' && application.from_date <= today ? 'Request early return' : 'Cancel request',
                          icon: 'i-lucide-undo-2',
                          disabled: cancellingId === application.id,
                          onSelect: () => cancelApplication(application)
                        }]]
                        : []),
                      [{ label: `Copy ID #${application.id}`, icon: 'i-lucide-copy', onSelect: () => copyLeaveId(application.id) }]
                    ]"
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

        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <article
            v-for="application in filteredApplications"
            :key="application.id"
            class="p-5 mobile-record"
          >
            <div class="mobile-record-heading flex items-start justify-between gap-3">
              <div>
                <p class="font-semibold">
                  {{ application.leave_type_name || `Leave #${application.leave_type_id}` }}
                </p><p class="mt-1 text-xs text-muted">
                  {{ formatDate(application.from_date) }}<span v-if="application.to_date !== application.from_date"> – {{ formatDate(application.to_date) }}</span> · {{ application.days_count }} day{{ application.days_count === 1 ? '' : 's' }}
                </p>
              </div><UBadge
                :label="application.status.charAt(0) + application.status.slice(1).toLowerCase()"
                :color="statusConfig(application.status).color"
                variant="soft"
              />
            </div><p
              v-if="application.reason"
              class="mt-3 text-sm leading-6 text-muted"
            >
              {{ application.reason }}
            </p><p
              v-if="application.rejection_reason"
              class="mt-3 rounded-xl bg-rose-50 p-3 text-xs leading-5 text-rose-800 dark:bg-rose-950/40 dark:text-rose-200"
            >
              {{ application.rejection_reason }}
            </p><UButton
              v-if="application.status === 'PENDING' || (application.status === 'APPROVED' && application.to_date >= today)"
              class="mt-3"
              size="sm"
              color="neutral"
              variant="soft"
              :loading="cancellingId === application.id"
              @click="cancelApplication(application)"
            >
              {{ application.status === 'APPROVED' && application.from_date <= today ? 'Request early return' : 'Cancel request' }}
            </UButton>
          </article>
        </div>

        <div
          v-if="!pending && !error && !list.active.value && !filteredApplications.length && !data?.applications.total"
          class="px-6 py-14 text-center"
        >
          <UIcon
            name="i-lucide-sparkles"
            class="mx-auto size-9 text-primary"
          /><p class="mt-3 text-sm font-semibold">
            No leave plans yet
          </p><p class="mx-auto mt-1 max-w-sm text-xs leading-5 text-muted">
            You haven’t applied for any leave. When you need a little time away, your request will show up here.
          </p><UButton
            class="mt-5"
            icon="i-lucide-plus"
            :disabled="!data?.types.length"
            @click="openApplication"
          >
            Request your first leave
          </UButton>
        </div>
        <ListEmptyState
          v-else-if="!pending && !error && !filteredApplications.length"
          title="No matching leave requests"
          :filtered="list.active.value"
          @reset="list.clear"
        />
      </section>
    </template>

    <section
      v-if="managementMode"
      class="people-card workforce-panel mt-7 overflow-hidden"
    >
      <div class="flex items-center justify-between border-b border-[var(--people-border)] p-5 sm:px-6">
        <div>
          <h3 class="font-semibold">
            Scoped leave requests
          </h3>
          <p class="mt-1 text-sm text-muted">
            Employees and requests are limited by your server-assigned scope.
          </p>
        </div>
        <UButton
          :to="workspace.link('/approvals')"
          icon="i-lucide-clipboard-check"
          color="neutral"
          variant="soft"
        >
          Open approvals
        </UButton>
      </div>
      <ListControls
        v-model:search="list.search.value"
        inset
        :active="list.active.value"
        :active-count="list.activeCount.value"
        search-placeholder="Search employee name or code"
        search-placeholder-mobile="Search employees"
        @clear="list.clear"
      >
        <ListDateRange
          :from="dates.from.value"
          :to="dates.to.value"
          @apply="dates.apply"
        />
        <template #quick>
          <UButton
            v-for="option in ['ALL', 'PENDING', 'APPROVED', 'REJECTED']"
            :key="option"
            size="sm"
            :variant="filter === option ? 'soft' : 'ghost'"
            :color="filter === option ? 'primary' : 'neutral'"
            :aria-pressed="filter === option"
            @click="filter = option"
          >
            {{ option === 'ALL' ? 'All statuses' : option.charAt(0) + option.slice(1).toLowerCase() }}
          </UButton>
        </template>
      </ListControls>
      <ListSkeleton
        v-if="pending && !data"
        variant="rows"
        :count="5"
      />
      <div
        v-if="filteredApplications.length"
        :class="{ 'people-refetching': pending }"
      >
        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <article
            v-for="application in filteredApplications"
            :key="application.id"
            class="flex flex-wrap items-center gap-3 p-4 mobile-record"
          >
            <div class="min-w-0 flex-1">
              <p class="font-semibold">
                {{ application.employee_name || `Employee #${application.employee_id}` }} <span class="font-normal text-muted">· {{ application.leave_type_name || `Leave #${application.leave_type_id}` }}</span>
              </p>
              <p class="mt-1 text-sm text-muted">
                {{ formatDate(application.from_date) }}<span v-if="application.to_date !== application.from_date"> – {{ formatDate(application.to_date) }}</span> · {{ application.days_count }} day(s)
              </p>
            </div>
            <UBadge
              :label="application.status"
              :color="statusConfig(application.status).color"
              variant="soft"
            />
            <UButton
              v-if="['PENDING', 'CANCELLATION_PENDING'].includes(application.status)"
              :to="workspace.link('/approvals')"
              size="sm"
              color="neutral"
              variant="soft"
            >
              Review
            </UButton>
          </article>
        </div>

        <div class="hidden overflow-x-auto md:block">
          <table class="people-table min-w-[740px]">
            <thead>
              <tr>
                <th>Employee</th>
                <th>Leave type</th>
                <ListSortableTh
                  :sort="list.sort.value"
                  label="Dates"
                  column="applied_at"
                  @sort="list.setSort"
                />
                <th class="text-right">
                  Days
                </th>
                <ListSortableTh
                  :sort="list.sort.value"
                  label="Status"
                  column="status"
                  @sort="list.setSort"
                />
                <th class="text-right">
                  Action
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="application in filteredApplications"
                :key="application.id"
              >
                <td class="font-semibold">
                  {{ application.employee_name || `Employee #${application.employee_id}` }}
                </td>
                <td>
                  {{ application.leave_type_name || `Leave #${application.leave_type_id}` }}
                </td>
                <td>
                  {{ formatDate(application.from_date) }}<span v-if="application.to_date !== application.from_date"> – {{ formatDate(application.to_date) }}</span>
                </td>
                <td class="text-right">
                  {{ application.days_count }}
                </td>
                <td>
                  <UBadge
                    :label="application.status"
                    :color="statusConfig(application.status).color"
                    variant="soft"
                    size="sm"
                  />
                </td>
                <td class="text-right">
                  <UButton
                    v-if="['PENDING', 'CANCELLATION_PENDING'].includes(application.status)"
                    :to="workspace.link('/approvals')"
                    size="xs"
                    color="neutral"
                    variant="soft"
                  >
                    Review
                  </UButton>
                  <span
                    v-else
                    class="text-xs text-muted"
                  >—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <ListEmptyState
        v-else-if="!pending && !error"
        title="No requests found"
        description="Leave requests are shown within your assigned scope."
        :filtered="list.active.value"
        @reset="list.clear"
      />
    </section>

    <LeavesApplyModal
      v-model:open="applyOpen"
      v-model:form="form"
      :estimated-days="estimatedDays"
      :selected-balance="selectedBalance"
      :form-valid="formValid"
      :submitting="submitting"
      @submit="submitApplication"
    />
    <ListPagination
      v-if="data?.applications"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="data?.applications?.total || 0"
      :total-pages="data?.applications?.total_pages"
      :loading="pending"
      label="requests"
    />
    <LeavesCancelModal
      v-model:reason="cancelReason"
      :target="cancelTarget"
      :cancelling-id="cancellingId"
      @close="cancelTarget = null"
      @confirm="confirmCancellation"
    />
  </div>
</template>
