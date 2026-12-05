<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { WorkArrangement, WorkArrangementType } from '#shared/types/work-arrangement'

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.workArrangements') })
const auth = useAuth()
const workspace = useWorkspace()
const api = useHrmsApi()
const toast = useToast()
const { copyText } = useClipboardToast()

function copyArrangementId(id: number) {
  void copyText(id, `Copied request #${id}`)
}
const employeeId = computed(() => auth.user.value?.employee_id)
const selfService = computed(() => workspace.current.value === 'MY')
const requestOpen = ref(false)
const submitting = ref(false)
const cancellingId = ref<number | null>(null)
const list = useListState({ status: 'ALL', sort_order: 'desc' }, '', { sortable: ['created_at', 'status'] })
const filter = list.field('status')
const dates = useListDateRange(list)
const form = reactive({ arrangement_type: 'WORK_FROM_HOME' as WorkArrangementType, from_date: localDateKey(), to_date: localDateKey(), reason: '', destination_location: '', contact_phone: '' })

const typeConfig: Record<WorkArrangementType, { label: string, description: string, icon: string, tone: string }> = {
  WORK_FROM_HOME: { label: 'Work from home', description: 'Request to work remotely from your residence', icon: 'i-lucide-house-wifi', tone: 'var(--people-forest)' },
  OUT_DUTY: { label: 'Out duty', description: 'Official work away from your workplace', icon: 'i-lucide-building-2', tone: 'var(--people-blue)' },
  FIELD_WORK: { label: 'Field work', description: 'Work at a client or field location', icon: 'i-lucide-map-pin', tone: 'var(--people-peach)' },
  OFFICE: { label: 'Office', description: 'Temporary office-based arrangement', icon: 'i-lucide-briefcase-business', tone: 'var(--people-mint)' }
}
const configFor = (type: WorkArrangementType | string) =>
  typeConfig[type as WorkArrangementType] ?? typeConfig.WORK_FROM_HOME

const { data: rawRequests, pending, error, refresh } = await useAsyncData('my-work-arrangements', async (_app, { signal }) => {
  if (selfService.value && !employeeId.value) return null
  return await api.request<PaginatedResponse<WorkArrangement>>('work-arrangements/', {
    signal, query: { ...list.query.value, ...dates.query.value, status: filter.value === 'ALL' ? undefined : filter.value, employee_id: selfService.value ? employeeId.value : undefined }
  })
}, { watch: [employeeId, selfService, list.query, dates.query, filter] })
const requests = useRetainedData(rawRequests)
const filtered = computed(() => requests.value?.items || [])
const requestDays = computed(() => {
  const from = new Date(`${form.from_date}T00:00:00`)
  const to = new Date(`${form.to_date}T00:00:00`)
  if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime()) || to < from) return 0
  return Math.floor((to.getTime() - from.getTime()) / 86400000) + 1
})
function arrangementDays(item: WorkArrangement): number {
  const from = new Date(`${item.from_date}T00:00:00`)
  const to = new Date(`${item.to_date}T00:00:00`)
  if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime()) || to < from) return 1
  return Math.floor((to.getTime() - from.getTime()) / 86400000) + 1
}
const formValid = computed(() => requestDays.value > 0 && form.reason.trim().length >= 5)

watch(selfService, (isSelfService) => {
  requestOpen.value = false
  list.clear()
  if (isSelfService && !employeeId.value) requests.value = null
})

function formatDate(value?: string | null) {
  if (!value) return '—'
  const date = new Date(value.includes('T') ? value : `${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}
function openRequest() {
  const currentToday = localDateKey()
  Object.assign(form, { arrangement_type: 'WORK_FROM_HOME', from_date: currentToday, to_date: currentToday, reason: '', destination_location: '', contact_phone: '' })
  requestOpen.value = true
}
async function submitRequest() {
  if (submitting.value) return
  if (!employeeId.value || !formValid.value) return
  submitting.value = true
  try {
    await api.request<WorkArrangement>('work-arrangements/', {
      method: 'POST',
      body: {
        employee_id: employeeId.value,
        arrangement_type: form.arrangement_type,
        from_date: form.from_date,
        to_date: form.to_date,
        reason: form.reason.trim(),
        destination_location: form.destination_location.trim() || null,
        contact_phone: form.contact_phone.trim() || null
      }
    })
    requestOpen.value = false
    toast.add({ title: 'Work arrangement requested', description: 'Your request is ready for review.', color: 'success', icon: 'i-lucide-circle-check' })
    await refresh()
  } catch (submitError) {
    const message = (submitError as { data?: { statusMessage?: string } }).data?.statusMessage
    toast.add({ title: 'Could not submit request', description: message || 'Check the dates and try again.', color: 'error' })
  } finally {
    submitting.value = false
  }
}
const cancelTarget = ref<WorkArrangement | null>(null)
const cancelReason = ref('')
function cancelRequest(item: WorkArrangement) {
  cancelReason.value = ''
  cancelTarget.value = item
}
async function confirmCancellation() {
  const item = cancelTarget.value
  if (!item) return
  cancellingId.value = item.id
  try {
    await api.request(`work-arrangements/${item.id}/cancel`, { method: 'PATCH' })
    toast.add({ title: 'Request cancelled', color: 'neutral', icon: 'i-lucide-ban' })
    cancelTarget.value = null
    await refresh()
  } catch (cancelError) {
    const message = (cancelError as { data?: { statusMessage?: string } }).data?.statusMessage
    toast.add({ title: 'Could not cancel request', description: message || 'Please try again.', color: 'error' })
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
      :has-data="Boolean(requests)"
    />
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          Work arrangements
        </h1><p class="mt-2 max-w-2xl text-sm leading-6 text-muted">
          {{ selfService ? 'Request to work from home and follow the status of your requests.' : 'Review work arrangement requests within your authorized scope.' }}
        </p>
      </div><UButton
        v-if="selfService"
        size="lg"
        icon="i-lucide-plus"
        :disabled="!employeeId"
        @click="openRequest"
      >
        New request
      </UButton>
    </div>

    <UAlert
      v-if="selfService && !employeeId"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-user-round-x"
      title="No employee profile is linked"
      description="Ask your administrator to link this account before creating requests."
    />
    <UAlert
      v-if="error"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      title="Updates could not be loaded"
      description="We couldn’t refresh your work arrangement requests right now. Please try again in a moment."
      :actions="[{ label: 'Refresh requests', onClick: () => refresh() }]"
    />
    <UAlert
      v-else-if="selfService"
      class="mt-6"
      color="info"
      variant="soft"
      icon="i-lucide-construction"
      title="Work from home requests are in progress"
      description="This feature is being built step by step. For now, you can submit and track work-from-home requests here."
    />

    <template v-if="selfService && employeeId">
      <div class="mt-7 max-w-xl">
        <article class="people-card workforce-panel flex items-start gap-4 p-5 mobile-record">
          <span
            class="grid size-10 shrink-0 place-items-center rounded-lg text-primary"
            :style="{ background: typeConfig.WORK_FROM_HOME.tone }"
          ><UIcon
            :name="typeConfig.WORK_FROM_HOME.icon"
            class="size-5"
          /></span><div>
            <h3 class="font-semibold">
              {{ typeConfig.WORK_FROM_HOME.label }}
            </h3><p class="mt-2 text-sm leading-6 text-muted">
              {{ typeConfig.WORK_FROM_HOME.description }}
            </p>
          </div>
        </article>
      </div>
      <section class="people-card workforce-panel mt-7 overflow-hidden">
        <div class="flex flex-col gap-4 border-b border-[var(--people-border)] p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h3 class="font-semibold">
              Request history
            </h3><p class="mt-1 text-sm text-muted">
              Current and previous work arrangements
            </p>
          </div>
        </div>
        <ListControls
          v-model:search="list.search.value"
          inset
          :active="list.active.value"
          :active-count="list.activeCount.value"
          search-placeholder="Search employee name or code"
          search-placeholder-mobile="Search requests"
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
          v-if="pending && !requests"
          variant="cards"
          :count="4"
          class="p-5 !mt-0"
        />
        <div
          v-if="filtered.length"
          class="grid gap-0 divide-y divide-[var(--people-border)] lg:grid-cols-2 lg:divide-x lg:divide-y-0"
          :class="{ 'people-refetching': pending }"
        >
          <article
            v-for="item in filtered"
            :key="item.id"
            class="p-5 sm:p-6 mobile-record"
          >
            <div class="mobile-record-heading flex items-start justify-between gap-3">
              <div class="flex min-w-0 items-center gap-3">
                <span
                  class="grid size-10 shrink-0 place-items-center rounded-xl"
                  :style="{ background: configFor(item.arrangement_type).tone }"
                ><UIcon
                  :name="configFor(item.arrangement_type).icon"
                  class="size-5"
                /></span><div class="min-w-0">
                  <h4 class="break-words font-semibold">
                    {{ configFor(item.arrangement_type).label }}
                  </h4><p class="mt-1 text-xs text-muted">
                    {{ formatDate(item.from_date) }}<span v-if="item.to_date !== item.from_date"> – {{ formatDate(item.to_date) }}</span> · {{ arrangementDays(item) }} day(s)
                  </p>
                </div>
              </div><div class="flex items-center gap-1.5">
                <StatusBadge :status="item.status" />
                <ApprovalTrail :summary="item.approval_summary" />
                <UDropdownMenu
                  :items="[
                    ...(['PENDING', 'APPROVED'].includes(item.status)
                      ? [[{ label: 'Cancel request', icon: 'i-lucide-undo-2', disabled: cancellingId === item.id, onSelect: () => cancelRequest(item) }]]
                      : []),
                    [{ label: `Copy ID #${item.id}`, icon: 'i-lucide-copy', onSelect: () => copyArrangementId(item.id) }]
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
              </div>
            </div><p class="mt-4 text-sm leading-6 text-muted">
              {{ item.reason }}
            </p><div
              v-if="item.destination_location"
              class="mt-3 flex items-center gap-2 text-xs text-muted"
            >
              <UIcon name="i-lucide-map-pin" />{{ item.destination_location }}
            </div><p
              v-if="item.rejection_reason"
              class="mt-3 rounded-xl bg-rose-50 p-3 text-xs leading-5 text-rose-800 dark:bg-rose-950/40 dark:text-rose-200"
            >
              {{ item.rejection_reason }}
            </p><UButton
              v-if="['PENDING', 'APPROVED'].includes(item.status)"
              class="mt-4"
              size="sm"
              color="neutral"
              variant="soft"
              :loading="cancellingId === item.id"
              :disabled="cancellingId === item.id"
              @click="cancelRequest(item)"
            >
              Cancel request
            </UButton>
          </article>
        </div>
        <ListEmptyState
          v-else-if="!pending && !error"
          title="No work arrangement requests"
          description="Your requests will appear here when you need to work from home."
          :filtered="list.active.value"
          icon="i-lucide-briefcase-business"
          @reset="list.clear"
        />
      </section>
    </template>

    <section
      v-else-if="!selfService"
      class="people-card workforce-panel mt-7 overflow-hidden"
    >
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
        v-if="pending && !requests"
        variant="rows"
        :count="5"
      />
      <UAlert
        v-if="error"
        class="m-5"
        color="warning"
        variant="soft"
        title="Requests could not be loaded"
        description="Refresh to try again. The list is restricted to your assigned scope."
        :actions="[{ label: 'Refresh', onClick: () => refresh() }]"
      />
      <div
        v-if="filtered.length"
        :class="{ 'people-refetching': pending }"
      >
        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <article
            v-for="item in filtered"
            :key="item.id"
            class="flex items-start gap-3 p-4 mobile-record"
          >
            <EmployeeAvatar
              :src="item.employee_photo_url"
              :name="item.employee_name || `Employee #${item.employee_id}`"
            />
            <div class="min-w-0 flex-1">
              <p class="font-semibold">
                {{ item.employee_name || `Employee #${item.employee_id}` }}
              </p>
              <p class="text-xs text-muted">
                {{ configFor(item.arrangement_type).label }} · {{ formatDate(item.from_date) }}<span v-if="item.to_date !== item.from_date"> – {{ formatDate(item.to_date) }}</span>
              </p>
              <p class="mt-1 text-sm text-muted">
                {{ item.reason }}
              </p>
            </div>
            <div class="flex items-center gap-1.5">
              <StatusBadge :status="item.status" />
              <ApprovalTrail :summary="item.approval_summary" />
              <UDropdownMenu
                :items="[[
                  { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) },
                  { label: `Copy ID #${item.id}`, icon: 'i-lucide-copy', onSelect: () => copyArrangementId(item.id) }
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
            </div>
          </article>
        </div>

        <div class="hidden overflow-x-auto md:block">
          <table class="people-table min-w-[780px]">
            <thead>
              <tr>
                <th>Employee</th>
                <th>Arrangement</th>
                <ListSortableTh
                  :sort="list.sort.value"
                  label="Dates"
                  column="created_at"
                  @sort="list.setSort"
                />
                <th>Reason</th>
                <ListSortableTh
                  :sort="list.sort.value"
                  label="Status"
                  column="status"
                  @sort="list.setSort"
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
                  <div class="flex items-center gap-2.5">
                    <EmployeeAvatar
                      :src="item.employee_photo_url"
                      :name="item.employee_name || `Employee #${item.employee_id}`"
                      size="sm"
                    />
                    <span class="font-semibold">{{ item.employee_name || `Employee #${item.employee_id}` }}</span>
                  </div>
                </td>
                <td>{{ configFor(item.arrangement_type).label }}</td>
                <td class="whitespace-nowrap">
                  {{ formatDate(item.from_date) }}<span v-if="item.to_date !== item.from_date"> – {{ formatDate(item.to_date) }}</span>
                </td>
                <td class="max-w-xs truncate text-muted">
                  {{ item.reason }}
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
                      { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.employee_id}`) },
                      { label: `Copy ID #${item.id}`, icon: 'i-lucide-copy', onSelect: () => copyArrangementId(item.id) }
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
      <ListEmptyState
        v-else-if="!pending && !error"
        title="No requests found"
        description="Work arrangement requests are shown within your assigned scope."
        :filtered="list.active.value"
        @reset="list.clear"
      />
    </section>

    <WorkArrangementsRequestModal
      v-model:open="requestOpen"
      v-model:form="form"
      :type-label="typeConfig[form.arrangement_type].label"
      :request-days="requestDays"
      :form-valid="formValid"
      :submitting="submitting"
      @submit="submitRequest"
    />
    <ListPagination
      v-if="requests"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="requests?.total || 0"
      :total-pages="requests?.total_pages"
      :loading="pending"
      label="requests"
    />
    <WorkArrangementsCancelModal
      :open="!!cancelTarget"
      :cancelling-id="cancellingId"
      @close="cancelTarget = null"
      @confirm="confirmCancellation"
    />
  </div>
</template>
