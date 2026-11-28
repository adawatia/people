<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { WorkArrangement, WorkArrangementType } from '#shared/types/work-arrangement'

const { t, locale } = useI18n()
useSeoMeta({ title: () => t('nav.workArrangements') })
const intlLocale = computed(() => locale.value === 'hi' ? 'hi-IN' : 'en-IN')
const auth = useAuth()
const workspace = useWorkspace()
const api = useHrmsApi()
const toast = useToast()

function copyArrangementId(id: number) {
  if (import.meta.client) {
    navigator.clipboard?.writeText(String(id))
    toast.add({ title: t('common.copiedRequest', { id }), color: 'success' })
  }
}
const employeeId = computed(() => auth.user.value?.employee_id)
const selfService = computed(() => workspace.current.value === 'MY')
const requestOpen = ref(false)
const submitting = ref(false)
const cancellingId = ref<number | null>(null)
const list = useListState({ status: 'ALL', sort_order: 'desc' })
const filter = list.field('status')
const today = new Date().toISOString().slice(0, 10)
const form = reactive({ arrangement_type: 'WORK_FROM_HOME' as WorkArrangementType, from_date: today, to_date: today, reason: '', destination_location: '', contact_phone: '' })

const typeConfig = computed<Record<WorkArrangementType, { label: string, description: string, icon: string, tone: string }>>(() => ({
  WORK_FROM_HOME: { label: t('workArrangements.types.WORK_FROM_HOME.label'), description: t('workArrangements.types.WORK_FROM_HOME.description'), icon: 'i-lucide-house-wifi', tone: 'var(--people-forest)' },
  OUT_DUTY: { label: t('workArrangements.types.OUT_DUTY.label'), description: t('workArrangements.types.OUT_DUTY.description'), icon: 'i-lucide-building-2', tone: 'var(--people-blue)' },
  FIELD_WORK: { label: t('workArrangements.types.FIELD_WORK.label'), description: t('workArrangements.types.FIELD_WORK.description'), icon: 'i-lucide-map-pin', tone: 'var(--people-peach)' },
  OFFICE: { label: t('workArrangements.types.OFFICE.label'), description: t('workArrangements.types.OFFICE.description'), icon: 'i-lucide-briefcase-business', tone: 'var(--people-mint)' }
}))

const { data: rawRequests, pending, error, refresh } = await useAsyncData('my-work-arrangements', async (_app, { signal }) => {
  if (selfService.value && !employeeId.value) return null
  return await api.request<PaginatedResponse<WorkArrangement>>('work-arrangements/', {
    signal, query: { ...list.query.value, status: filter.value === 'ALL' ? undefined : filter.value, employee_id: selfService.value ? employeeId.value : undefined }
  })
}, { watch: [employeeId, selfService, list.query, filter] })
const requests = useRetainedData(rawRequests)
const filtered = computed(() => requests.value?.items || [])
const requestDays = computed(() => {
  const from = new Date(`${form.from_date}T00:00:00`)
  const to = new Date(`${form.to_date}T00:00:00`)
  return to >= from ? Math.floor((to.getTime() - from.getTime()) / 86400000) + 1 : 0
})
const formValid = computed(() => requestDays.value > 0 && form.reason.trim().length >= 5)

watch(selfService, (isSelfService) => {
  requestOpen.value = false
  filter.value = 'ALL'
  if (isSelfService && !employeeId.value) requests.value = null
})

function formatDate(value?: string | null) {
  if (!value) return '—'
  const date = new Date(value.includes('T') ? value : `${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat(intlLocale.value, { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}
function openRequest() {
  Object.assign(form, { arrangement_type: 'WORK_FROM_HOME', from_date: today, to_date: today, reason: '', destination_location: '', contact_phone: '' })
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
    toast.add({ title: t('workArrangements.toasts.submittedTitle'), description: t('workArrangements.toasts.submittedDesc'), color: 'success', icon: 'i-lucide-circle-check' })
    await refresh()
  } catch (submitError) {
    const message = (submitError as { data?: { statusMessage?: string } }).data?.statusMessage
    toast.add({ title: t('workArrangements.toasts.submitErrorTitle'), description: message || t('workArrangements.toasts.submitErrorDesc'), color: 'error' })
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
    toast.add({ title: t('workArrangements.toasts.cancelled'), color: 'neutral', icon: 'i-lucide-ban' })
    cancelTarget.value = null
    await refresh()
  } catch (cancelError) {
    const message = (cancelError as { data?: { statusMessage?: string } }).data?.statusMessage
    toast.add({ title: t('leaves.toasts.cancelErrorTitle'), description: message || t('common.tryAgainMoment'), color: 'error' })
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
          {{ t('nav.workArrangements') }}
        </h1><p class="mt-2 max-w-2xl text-sm leading-6 text-muted">
          {{ selfService ? t('workArrangements.selfSubtitle') : t('workArrangements.scopedSubtitle') }}
        </p>
      </div><UButton
        v-if="selfService"
        size="lg"
        icon="i-lucide-plus"
        :disabled="!employeeId"
        @click="openRequest"
      >
        {{ t('workArrangements.newRequest') }}
      </UButton>
    </div>

    <UAlert
      v-if="selfService && !employeeId"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-user-round-x"
      :title="t('common.noLinkedEmployeeTitle')"
      :description="t('workArrangements.noLinkedEmployeeDesc')"
    />
    <UAlert
      v-if="error"
      class="mt-6"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('common.updatesLoadErrorTitle')"
      :description="t('workArrangements.loadErrorDesc')"
      :actions="[{ label: t('workArrangements.refreshRequests'), onClick: () => refresh() }]"
    />
    <UAlert
      v-else-if="selfService"
      class="mt-6"
      color="info"
      variant="soft"
      icon="i-lucide-construction"
      :title="t('workArrangements.wfhNoticeTitle')"
      :description="t('workArrangements.wfhNoticeDesc')"
    />

    <template v-if="selfService && employeeId">
      <div class="mt-7 max-w-xl">
        <article class="people-card flex items-start gap-4 p-5">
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
      <section class="people-card mt-7 overflow-hidden">
        <div class="flex flex-col gap-4 border-b border-[var(--people-border)] p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h3 class="font-semibold">
              {{ t('workArrangements.historyHeading') }}
            </h3><p class="mt-1 text-sm text-muted">
              {{ t('workArrangements.historySubtitle') }}
            </p>
          </div>
        </div>
        <ListControls
          v-model:search="list.search.value"
          v-model:sort-by="list.sortBy.value"
          v-model:sort-order="list.sortOrder.value"
          :active="list.active.value"
          :sorts="[{ label: t('common.submitted'), value: 'created_at' }, { label: t('common.status'), value: 'status' }]"
          :search-placeholder="t('workArrangements.searchPlaceholder')"
          @clear="list.clear"
        >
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
              {{ option === 'ALL' ? t('common.allStatuses') : t(`workflow.status.${option}`) }}
            </UButton>
          </template>
        </ListControls>
        <div
          v-if="pending && !requests"
          class="grid gap-4 p-5 sm:grid-cols-2"
        >
          <USkeleton
            v-for="index in 4"
            :key="index"
            class="h-40 rounded-2xl"
          />
        </div>
        <div
          v-if="filtered.length"
          class="grid gap-0 divide-y divide-[var(--people-border)] lg:grid-cols-2 lg:divide-x lg:divide-y-0"
        >
          <article
            v-for="item in filtered"
            :key="item.id"
            class="p-5 sm:p-6"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="flex min-w-0 items-center gap-3">
                <span
                  class="grid size-10 shrink-0 place-items-center rounded-xl"
                  :style="{ background: typeConfig[item.arrangement_type].tone }"
                ><UIcon
                  :name="typeConfig[item.arrangement_type].icon"
                  class="size-5"
                /></span><div class="min-w-0">
                  <h4 class="break-words font-semibold">
                    {{ typeConfig[item.arrangement_type].label }}
                  </h4><p class="mt-1 text-xs text-muted">
                    {{ formatDate(item.from_date) }}<span v-if="item.to_date !== item.from_date"> – {{ formatDate(item.to_date) }}</span> · {{ Math.floor((new Date(`${item.to_date}T00:00:00`).getTime() - new Date(`${item.from_date}T00:00:00`).getTime()) / 86400000) + 1 }} {{ t('reports.daysUnit') }}
                  </p>
                </div>
              </div><div class="flex items-center gap-1.5">
                <StatusBadge :status="item.status" />
                <ApprovalTrail :summary="item.approval_summary" />
                <UDropdownMenu
                  :items="[
                    ...(['PENDING', 'APPROVED'].includes(item.status)
                      ? [[{ label: t('common.cancelRequest'), icon: 'i-lucide-undo-2', disabled: cancellingId === item.id, onSelect: () => cancelRequest(item) }]]
                      : []),
                    [{ label: t('common.copyId', { id: item.id }), icon: 'i-lucide-copy', onSelect: () => copyArrangementId(item.id) }]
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
              {{ t('common.cancelRequest') }}
            </UButton>
          </article>
        </div>
        <ListEmptyState
          v-else-if="!pending && !error"
          :title="t('workArrangements.emptyTitle')"
          :description="t('workArrangements.emptyDesc')"
          :filtered="list.active.value"
          icon="i-lucide-briefcase-business"
          @reset="list.clear"
        />
      </section>
    </template>

    <section
      v-else-if="!selfService"
      class="people-card mt-7 overflow-hidden"
    >
      <ListControls
        v-model:search="list.search.value"
        v-model:sort-by="list.sortBy.value"
        v-model:sort-order="list.sortOrder.value"
        :active="list.active.value"
        :sorts="[{ label: t('common.submitted'), value: 'created_at' }, { label: t('common.status'), value: 'status' }]"
        :search-placeholder="t('reports.searchPlaceholder')"
        @clear="list.clear"
      >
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
            {{ option === 'ALL' ? t('common.allStatuses') : t(`workflow.status.${option}`) }}
          </UButton>
        </template>
      </ListControls>
      <div
        v-if="pending && !requests"
        class="space-y-3 p-5"
      >
        <USkeleton
          v-for="index in 5"
          :key="index"
          class="h-14 w-full"
        />
      </div>
      <UAlert
        v-if="error"
        class="m-5"
        color="warning"
        variant="soft"
        :title="t('common.requestsLoadErrorTitle')"
        :description="t('workArrangements.scopedLoadErrorDesc')"
        :actions="[{ label: t('common.refresh'), onClick: () => refresh() }]"
      />
      <div
        v-if="filtered.length"
        class="divide-y divide-[var(--people-border)]"
      >
        <article
          v-for="item in filtered"
          :key="item.id"
          class="flex flex-wrap items-center gap-3 p-5 sm:px-6"
        >
          <EmployeeAvatar
            :src="item.employee_photo_url"
            :name="item.employee_name || t('common.employeeFallback', { id: item.employee_id })"
          />
          <div class="min-w-0 flex-1">
            <p class="font-semibold">
              {{ item.employee_name || t('common.employeeFallback', { id: item.employee_id }) }}
            </p>
            <p class="text-xs text-muted">
              {{ typeConfig[item.arrangement_type].label }} · {{ formatDate(item.from_date) }}<span v-if="item.to_date !== item.from_date"> – {{ formatDate(item.to_date) }}</span>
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
                { label: t('common.copyId', { id: item.id }), icon: 'i-lucide-copy', onSelect: () => copyArrangementId(item.id) }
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
      <ListEmptyState
        v-else-if="!pending && !error"
        :title="t('common.noRequestsFound')"
        :description="t('workArrangements.scopedEmptyDesc')"
        :filtered="list.active.value"
        @reset="list.clear"
      />
    </section>

    <UModal
      v-model:open="requestOpen"
      :title="t('workArrangements.modalTitle')"
      :description="t('workArrangements.modalDesc')"
    >
      <template #body>
        <div class="mt-6 grid gap-5 sm:grid-cols-2">
          <UFormField
            :label="t('common.from')"
            required
          >
            <UInput
              v-model="form.from_date"
              class="w-full"
              type="date"
              size="xl"
              :min="today"
            />
          </UFormField><UFormField
            :label="t('common.to')"
            :error="requestDays <= 0 ? t('leaves.invalidDateRange') : undefined"
            required
          >
            <UInput
              v-model="form.to_date"
              class="w-full"
              type="date"
              size="xl"
              :min="form.from_date"
            />
          </UFormField><UFormField
            class="sm:col-span-2"
            :label="t('workArrangements.contactPhone')"
            :help="t('workArrangements.contactPhoneHelp')"
          >
            <UInput
              v-model="form.contact_phone"
              class="w-full"
              size="xl"
              type="tel"
              icon="i-lucide-phone"
            />
          </UFormField><UFormField
            class="sm:col-span-2"
            :label="t('common.reason')"
            :error="form.reason && form.reason.trim().length < 5 ? t('common.min5Chars') : undefined"
            required
          >
            <UTextarea
              v-model="form.reason"
              class="w-full"
              :rows="4"
              :placeholder="t('workArrangements.reasonPlaceholder')"
            />
          </UFormField>
        </div><div class="mt-5 rounded-2xl bg-[var(--people-forest)] p-4 text-sm">
          <span class="font-semibold">{{ requestDays }} {{ t('reports.daysUnit') }}</span><span class="ml-2 text-muted">· {{ typeConfig[form.arrangement_type].label }}</span>
        </div><div class="sticky bottom-0 -mx-5 mt-6 flex flex-col-reverse gap-3 border-t border-[var(--people-border)] bg-[var(--people-surface)] px-5 pt-4 sm:static sm:mx-0 sm:flex-row sm:justify-end sm:border-0 sm:p-0">
          <UButton
            color="neutral"
            variant="soft"
            @click="requestOpen = false"
          >
            {{ t('common.cancel') }}
          </UButton><UButton
            icon="i-lucide-send"
            :loading="submitting"
            :disabled="submitting || !formValid"
            @click="submitRequest"
          >
            {{ t('common.submitRequest') }}
          </UButton>
        </div>
      </template>
    </UModal>
    <ListPagination
      v-if="requests"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="requests?.total || 0"
      :total-pages="requests?.total_pages"
      :loading="pending"
      :label="t('common.requestsLabel')"
    />
    <UModal
      :open="!!cancelTarget"
      :title="t('common.cancelRequest')"
      :description="t('workArrangements.cancelModalDesc')"
      @update:open="value => { if (!value && !cancellingId) cancelTarget = null }"
    >
      <template #body>
        <p class="text-sm text-muted">
          {{ t('workArrangements.cancelModalBody') }}
        </p>
      </template>
      <template #footer>
        <UButton
          color="neutral"
          variant="outline"
          :disabled="!!cancellingId"
          @click="cancelTarget = null"
        >
          {{ t('common.keepRequest') }}
        </UButton>
        <UButton
          color="error"
          :loading="!!cancellingId"
          :disabled="!!cancellingId"
          @click="confirmCancellation"
        >
          {{ t('common.confirmCancellation') }}
        </UButton>
      </template>
    </UModal>
  </div>
</template>
