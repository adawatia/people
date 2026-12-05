<script setup lang="ts">
import type { Employee, EmployeePage } from '#shared/types/employee'

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.employees') })
const api = useHrmsApi()
const { copyText } = useClipboardToast()
const { canResetEmployee } = useHrPasswordReset()
const resetTarget = ref<Employee | null>(null)

function employeeActions(employee: Employee) {
  return [[
    { label: t('workflow.actions.viewEmployee'), icon: 'i-lucide-user-round', onSelect: () => navigateTo(`/employees/${employee.id}`) },
    { label: 'Copy employee code', icon: 'i-lucide-copy', onSelect: () => copyEmployeeCode(employee.employee_code) },
    ...(canResetEmployee(employee.id)
      ? [{ label: 'Reset password', icon: 'i-lucide-key-round', onSelect: () => { resetTarget.value = employee } }]
      : [])
  ]]
}

async function copyEmployeeCode(code: string) {
  await copyText(code, `Copied ${code}`)
}
const list = useListState({ status: 'ACTIVE', unit_id: '0', department_id: '0', designation_id: '0', sort_order: 'asc' }, '', { sortable: ['name', 'status'] })
const search = list.search
const status = list.field('status')
const unitId = computed({ get: () => Number(list.field('unit_id').value), set: (value) => {
  void list.update({ unit_id: value, department_id: 0 })
} })
const departmentId = computed({ get: () => Number(list.field('department_id').value), set: (value) => {
  void list.update({ department_id: value })
} })
const designation = list.field('designation_id')
const designationId = computed({
  get: () => Number(designation.value) || 0,
  set: (value) => { designation.value = String(value) }
})
const { data: rawData, pending, error, refresh } = await useAsyncData('employees', (_app, { signal }) => api.request<EmployeePage>('employees/', { signal, query: { ...list.query.value, unit_id: unitId.value || undefined, department_id: departmentId.value || undefined, designation_id: designationId.value || undefined, status: status.value === 'ALL' ? undefined : status.value } }), { watch: [list.query, unitId, departmentId, designationId, status] })
const data = useRetainedData(rawData)
// ERP owns employee records; authorized HR can separately recover login access.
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
          Employees
        </h1><p class="mt-2 text-sm text-muted">
          Find people and view their employment and reporting information.
        </p>
      </div><UAlert
        class="max-w-md"
        color="info"
        variant="soft"
        icon="i-lucide-database"
        title="Employee records are managed by ERP"
        description="Create or provision employees in ERP. Changes will sync here automatically."
      />
    </div>
    <ListControls
      v-model:search="search"
      :active="list.active.value"
      :active-count="list.activeCount.value"
      search-placeholder="Search by name, code, or email"
      search-placeholder-mobile="Search employees"
      @clear="list.clear"
    >
      <UFormField label="Unit">
        <RemoteSelect
          v-model="unitId"
          endpoint="org/units"
          label="All units"
          clearable
        />
      </UFormField>
      <UFormField label="Department">
        <RemoteSelect
          v-model="departmentId"
          endpoint="org/departments"
          label="All departments"
          clearable
          :filters="{ unit_id: unitId || undefined }"
        />
      </UFormField>
      <UFormField label="Designation">
        <RemoteSelect
          v-model="designationId"
          endpoint="designations/"
          label="All designations"
          clearable
        />
      </UFormField>
      <UFormField label="Status">
        <USelect
          v-model="status"
          :items="[{ label: 'Active', value: 'ACTIVE' }, { label: 'Inactive', value: 'INACTIVE' }, { label: 'All statuses', value: 'ALL' }]"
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
      title="Updates could not be loaded"
      description="We couldn’t refresh employee details right now. Please try again in a moment."
      :actions="[{ label: 'Refresh people', onClick: () => refresh() }]"
    />
    <section class="people-card workforce-panel mt-5 overflow-hidden">
      <div class="flex items-center justify-between border-b border-[var(--people-border)] px-5 py-4">
        <p class="text-sm text-muted">
          <span class="font-semibold text-highlighted">{{ data?.total || 0 }}</span> employees
        </p><p class="text-xs text-muted">
          Page {{ data?.page || 1 }} of {{ data?.total_pages || 1 }}
        </p>
      </div>
      <ListSkeleton
        v-if="pending && !data"
        variant="table"
        :count="6"
      />
      <ListEmptyState
        v-else-if="!error && !data?.items.length"
        title="No employees found"
        description="Employee records appear here after they are provisioned in ERP."
        :filtered="list.active.value"
        icon="i-lucide-users-round"
        @reset="list.clear"
      />
      <div
        v-else-if="data?.items.length"
        :class="{ 'people-refetching': pending }"
      >
        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <NuxtLink
            v-for="item in data.items"
            :key="item.id"
            :to="`/employees/${item.id}`"
            class="mobile-employee-link"
          ><EmployeeAvatar
            :src="item.photo_url"
            :name="item.full_name || `${item.first_name} ${item.last_name || ''}`"
          /><div class="min-w-0 flex-1"><div class="mobile-record-heading flex items-start justify-between gap-3"><p class="break-words font-semibold">{{ item.full_name || `${item.first_name} ${item.last_name || ''}` }}</p><UBadge
            :color="item.status === 'ACTIVE' ? 'success' : 'neutral'"
            variant="soft"
            size="sm"
          >{{ item.status }}</UBadge></div><p class="mt-1 break-words text-sm text-muted">{{ item.designation_name || 'No designation' }} · {{ item.employee_code }}</p><p class="mt-1 break-words text-xs text-muted">{{ item.department_name || 'No department' }} · {{ item.unit_name || 'No unit' }}</p><p class="mt-2 text-xs text-muted">{{ item.official_email || 'No email' }} · {{ item.employment_type }}</p></div></NuxtLink>
        </div>
        <div
          class="hidden overflow-x-auto md:block"
          tabindex="0"
          aria-label="Scrollable comparison table"
        >
          <table class="people-table min-w-[780px]">
            <thead>
              <tr>
                <ListSortableTh
                  :sort="list.sort.value"
                  label="Employee"
                  column="name"
                  @sort="list.setSort"
                />
                <th>
                  Role
                </th>
                <th>
                  Organization
                </th>
                <th>
                  Type
                </th>
                <ListSortableTh
                  :sort="list.sort.value"
                  label="Status"
                  column="status"
                  align="right"
                  @sort="list.setSort"
                />
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in data.items"
                :key="item.id"
              >
                <td>
                  <NuxtLink
                    :to="`/employees/${item.id}`"
                    class="flex items-center gap-2.5"
                  ><EmployeeAvatar
                    :src="item.photo_url"
                    :name="item.full_name || `${item.first_name} ${item.last_name || ''}`"
                  /><span><span class="block font-semibold">{{ item.full_name || `${item.first_name} ${item.last_name || ''}` }}</span><span class="mt-0.5 block text-xs text-muted">{{ item.employee_code }} · {{ item.official_email || 'No email' }}</span></span></NuxtLink>
                </td><td>
                  {{ item.designation_name || '—' }}
                </td><td>
                  <span class="block">{{ item.department_name || '—' }}</span><span class="text-xs text-muted">{{ item.unit_name }}</span>
                </td><td>
                  {{ item.employment_type }}
                </td><td class="px-6 py-4 text-right">
                  <div class="inline-flex items-center justify-end gap-1.5">
                    <StatusBadge :status="item.status" />
                    <UDropdownMenu
                      :items="employeeActions(item)"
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
    </section>
    <ListPagination
      v-if="data"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="data?.total || 0"
      :total-pages="data?.total_pages"
      :loading="pending"
      label="employees"
    />
    <EmployeesPasswordResetModal
      v-if="resetTarget && canResetEmployee(resetTarget.id)"
      :key="resetTarget.id"
      :employee="resetTarget"
      @close="resetTarget = null"
    />
  </div>
</template>
