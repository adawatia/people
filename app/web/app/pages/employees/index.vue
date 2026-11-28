<script setup lang="ts">
import type { EmployeePage } from '#shared/types/employee'

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.employees') })
const api = useHrmsApi()
const toast = useToast()

function copyEmployeeCode(code: string) {
  if (import.meta.client) {
    navigator.clipboard?.writeText(code)
    toast.add({ title: t('employees.copiedCode', { code }), color: 'success' })
  }
}
const list = useListState({ status: 'ACTIVE', unit_id: '0', department_id: '0', sort_order: 'asc' })
const search = list.search
const status = list.field('status')
const unitId = computed({ get: () => Number(list.field('unit_id').value), set: (value) => {
  void list.update({ unit_id: value, department_id: 0 })
} })
const departmentId = computed({ get: () => Number(list.field('department_id').value), set: (value) => {
  void list.update({ department_id: value })
} })
const { data: rawData, pending, error, refresh } = useLazyAsyncData('employees', (_app, { signal }) => api.request<EmployeePage>('employees/', { signal, query: { ...list.query.value, unit_id: unitId.value || undefined, department_id: departmentId.value || undefined, status: status.value === 'ALL' ? undefined : status.value } }), { watch: [list.query, unitId, departmentId, status] })
const data = useRetainedData(rawData)
// Employee records are provisioned and maintained in ERP; this page is read-only.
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
          {{ t('nav.employees') }}
        </h1><p class="mt-2 text-sm text-muted">
          {{ t('employees.subtitle') }}
        </p>
      </div><UAlert
        class="max-w-md"
        color="info"
        variant="soft"
        icon="i-lucide-database"
        :title="t('employees.erpManagedTitle')"
        :description="t('employees.erpManagedDesc')"
      />
    </div>
    <ListControls
      v-model:search="search"
      v-model:sort-by="list.sortBy.value"
      v-model:sort-order="list.sortOrder.value"
      :active="list.active.value"
      :sorts="[{ label: t('reports.sorts.employeeCode'), value: 'employee_code' }, { label: t('reports.sorts.name'), value: 'name' }, { label: t('common.status'), value: 'status' }]"
      :search-placeholder="t('employees.searchPlaceholder')"
      @clear="list.clear"
    >
      <UFormField :label="t('workflows.fields.unit')">
        <RemoteSelect
          v-model="unitId"
          endpoint="org/units"
          :label="t('workflows.fields.allUnits')"
          clearable
        />
      </UFormField>
      <UFormField :label="t('workflows.fields.department')">
        <RemoteSelect
          v-model="departmentId"
          endpoint="org/departments"
          :label="t('employees.allDepartments')"
          clearable
          :filters="{ unit_id: unitId || undefined }"
        />
      </UFormField>
      <UFormField :label="t('common.status')">
        <USelect
          v-model="status"
          :items="[{ label: t('workflow.status.ACTIVE'), value: 'ACTIVE' }, { label: t('workflow.status.INACTIVE'), value: 'INACTIVE' }, { label: t('common.allStatuses'), value: 'ALL' }]"
          class="w-full"
        />
      </UFormField>
    </ListControls>
    <UAlert
      v-if="error"
      class="mt-5"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('common.updatesLoadErrorTitle')"
      :description="t('employees.loadErrorDesc')"
      :actions="[{ label: t('employees.refreshPeople'), onClick: () => refresh() }]"
    />
    <section class="people-card mt-5 overflow-hidden">
      <div class="flex items-center justify-between border-b border-[var(--people-border)] px-5 py-4">
        <p class="text-sm text-muted">
          <span class="font-semibold text-highlighted">{{ data?.total || 0 }}</span> {{ t('reports.employeesLabel') }}
        </p><p class="text-xs text-muted">
          {{ t('common.pageOf', { page: data?.page || 1, pages: data?.total_pages || 1 }) }}
        </p>
      </div>
      <div
        v-if="pending && !data"
        class="space-y-3 p-5"
      >
        <USkeleton
          v-for="i in 7"
          :key="i"
          class="h-16 w-full"
        />
      </div>
      <ListEmptyState
        v-else-if="!error && !data?.items.length"
        :title="t('employees.emptyTitle')"
        :description="t('employees.emptyDesc')"
        :filtered="list.active.value"
        icon="i-lucide-users-round"
        @reset="list.clear"
      />
      <div v-else-if="data?.items.length">
        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <NuxtLink
            v-for="item in data.items"
            :key="item.id"
            :to="`/employees/${item.id}`"
            class="flex gap-3 p-4"
          ><EmployeeAvatar
            :src="item.photo_url"
            :name="item.full_name || `${item.first_name} ${item.last_name || ''}`"
          /><div class="min-w-0 flex-1"><div class="flex items-start justify-between gap-3"><p class="break-words font-semibold">{{ item.full_name || `${item.first_name} ${item.last_name || ''}` }}</p><UBadge
            :color="item.status === 'ACTIVE' ? 'success' : 'neutral'"
            variant="soft"
            size="sm"
          >{{ t(`workflow.status.${item.status}`) }}</UBadge></div><p class="mt-1 break-words text-sm text-muted">{{ item.designation_name || t('employees.noDesignation') }} · {{ item.employee_code }}</p><p class="mt-1 break-words text-xs text-muted">{{ item.department_name || t('owner.noDepartment') }} · {{ item.unit_name || t('owner.noUnit') }}</p><p class="mt-2 text-xs text-muted">{{ item.official_email || t('employees.noEmail') }} · {{ item.employment_type }}</p></div></NuxtLink>
        </div>
        <div
          class="hidden overflow-x-auto md:block"
          tabindex="0"
          :aria-label="t('leaves.tableAria')"
        >
          <table class="w-full min-w-[780px] text-left text-sm">
            <thead class="bg-muted/5 text-xs uppercase tracking-wide text-muted">
              <tr>
                <th class="px-6 py-3">
                  {{ t('reports.columns.employee') }}
                </th><th class="px-4 py-3">
                  {{ t('profile.fields.role') }}
                </th><th class="px-4 py-3">
                  {{ t('nav.organization') }}
                </th><th class="px-4 py-3">
                  {{ t('employees.typeCol') }}
                </th><th class="px-6 py-3 text-right">
                  {{ t('common.status') }}
                </th>
              </tr>
            </thead><tbody class="divide-y divide-[var(--people-border)]">
              <tr
                v-for="item in data.items"
                :key="item.id"
                class="hover:bg-muted/5"
              >
                <td class="px-6 py-4">
                  <NuxtLink
                    :to="`/employees/${item.id}`"
                    class="flex items-center gap-3"
                  ><EmployeeAvatar
                    :src="item.photo_url"
                    :name="item.full_name || `${item.first_name} ${item.last_name || ''}`"
                  /><span><span class="block font-semibold">{{ item.full_name || `${item.first_name} ${item.last_name || ''}` }}</span><span class="mt-0.5 block text-xs text-muted">{{ item.employee_code }} · {{ item.official_email || t('employees.noEmail') }}</span></span></NuxtLink>
                </td><td class="px-4 py-4">
                  {{ item.designation_name || '—' }}
                </td><td class="px-4 py-4">
                  <span class="block">{{ item.department_name || '—' }}</span><span class="text-xs text-muted">{{ item.unit_name }}</span>
                </td><td class="px-4 py-4">
                  {{ item.employment_type }}
                </td><td class="px-6 py-4 text-right">
                  <div class="inline-flex items-center justify-end gap-1.5">
                    <StatusBadge :status="item.status" />
                    <UDropdownMenu
                      :items="[[
                        { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${item.id}`) },
                        { label: t('employees.copyEmployeeCode'), icon: 'i-lucide-copy', onSelect: () => copyEmployeeCode(item.employee_code) }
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
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div
        v-if="(data?.total_pages || 1) > 1"
        class="flex justify-end border-t border-[var(--people-border)] p-4"
      />
    </section>
    <ListPagination
      v-if="data"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="data?.total || 0"
      :total-pages="data?.total_pages"
      :loading="pending"
      :label="t('reports.employeesLabel')"
    />
  </div>
</template>
