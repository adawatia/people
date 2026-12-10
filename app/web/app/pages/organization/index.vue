<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { Department, Designation, Organization, Unit } from '#shared/types/organization'
import type { OrganizationDetailsPayload } from '~/components/organization/DetailsModal.vue'

type Tab = 'units' | 'departments' | 'designations'
useSeoMeta({ title: 'Organization' })
const { t } = useI18n()
const auth = useAuth()
const toast = useToast()
const { setBranding } = useOrgBranding()
const api = useHrmsApi()
const list = useListState({ tab: 'units', unit_id: '0', unit_status: 'ALL', department_status: 'ALL', designation_status: 'ALL', sort_order: 'asc' }, '', { sortable: ['name'], preserve: ['tab'] })
const tabField = list.field('tab')
const activeTab = computed<Tab>({
  get: () => tabField.value === 'departments' || tabField.value === 'designations' ? tabField.value : 'units',
  set: (next) => { void list.update({ tab: next, unit_id: 0, unit_status: 'ALL', department_status: 'ALL', designation_status: 'ALL' }) }
})
const unit = list.field('unit_id')
const departmentUnit = computed({
  get: () => Number(unit.value) || 0,
  set: (value) => { unit.value = String(value) }
})
const unitStatus = list.field('unit_status')
const departmentStatus = list.field('department_status')
const designationStatus = list.field('designation_status')
const statusOptions = [
  { label: 'All statuses', value: 'ALL' },
  { label: 'Active', value: 'ACTIVE' },
  { label: 'Inactive', value: 'INACTIVE' }
]
const activeStatusField = computed(() => {
  if (activeTab.value === 'units') return unitStatus.value
  if (activeTab.value === 'departments') return departmentStatus.value
  return designationStatus.value
})
const activeCount = computed(() => Number(Boolean(list.search.value.trim() || list.query.value.search))
  + Number(activeTab.value === 'departments' && Boolean(departmentUnit.value))
  + Number(activeStatusField.value !== 'ALL'))
const activeFilterChips = computed(() => {
  const chips: { key: string, label: string, value: string, onClear: () => void }[] = []
  if (activeTab.value === 'departments' && departmentUnit.value) {
    chips.push({
      key: 'unit',
      label: 'Unit',
      value: `#${departmentUnit.value}`,
      onClear: () => {
        departmentUnit.value = 0
      }
    })
  }
  if (activeStatusField.value !== 'ALL') {
    chips.push({
      key: 'status',
      label: 'Status',
      value: activeStatusField.value === 'ACTIVE' ? 'Active' : 'Inactive',
      onClear: () => {
        if (activeTab.value === 'units') unitStatus.value = 'ALL'
        else if (activeTab.value === 'departments') departmentStatus.value = 'ALL'
        else designationStatus.value = 'ALL'
      }
    })
  }
  return chips
})
const { data: organization, pending: organizationPending, error: organizationError, refresh: refreshOrganization } = await useAsyncData(
  'organization-profile',
  () => api.request<Organization>('org/organization')
)
watch(organization, (org) => {
  if (org) setBranding(org)
}, { immediate: true })

const canManageBranding = computed(() => Boolean(
  auth.user.value?.is_superuser
  || (
    auth.user.value?.business_role === 'HR_ADMIN'
    && auth.user.value?.scope_type === 'ORGANIZATION'
    && auth.hasPermission('system.configure')
  )
))
const canEditDetails = computed(() => Boolean(auth.user.value?.is_superuser))

const detailsModalOpen = ref(false)
const savingDetails = ref(false)

async function saveDetails(payload: OrganizationDetailsPayload) {
  if (savingDetails.value) return
  savingDetails.value = true
  try {
    const updated = await api.request<Organization>('org/organization', {
      method: 'PATCH',
      body: payload
    })
    setBranding(updated)
    await refreshOrganization()
    detailsModalOpen.value = false
    toast.add({
      title: 'Organization details updated',
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string, detail?: string }, statusMessage?: string }
    toast.add({
      title: 'Could not update organization details',
      description: candidate.data?.statusMessage || candidate.data?.detail || candidate.statusMessage || '',
      color: 'error'
    })
  } finally {
    savingDetails.value = false
  }
}

const logoModalOpen = ref(false)
const logoInput = ref('')
const savingLogo = ref(false)
const orgLogoBroken = ref(false)
watch(() => organization.value?.logo_url, () => {
  orgLogoBroken.value = false
})

function openLogoModal() {
  logoInput.value = organization.value?.logo_url || ''
  logoModalOpen.value = true
}

async function saveLogo(value: string | null) {
  if (savingLogo.value) return
  savingLogo.value = true
  try {
    const updated = await api.request<Organization>('org/organization/branding', {
      method: 'PATCH',
      body: { logo_url: value ? value.trim() : null }
    })
    setBranding(updated)
    await refreshOrganization()
    logoModalOpen.value = false
    toast.add({
      title: updated.logo_url ? t('organization.branding.saved') : t('organization.branding.removed'),
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string, detail?: string }, statusMessage?: string }
    toast.add({
      title: t('organization.branding.saveError'),
      description: candidate.data?.statusMessage || candidate.data?.detail || candidate.statusMessage || '',
      color: 'error'
    })
  } finally {
    savingLogo.value = false
  }
}
const organizationDetails = computed(() => {
  if (!organization.value) return []
  return [
    { label: 'Organization name', value: organization.value.name },
    { label: 'Organization code', value: organization.value.short_name },
    { label: 'ERP ID', value: organization.value.erp_id },
    { label: 'Industry', value: organization.value.industry },
    { label: 'Address line 1', value: organization.value.address_line1 },
    { label: 'Address line 2', value: organization.value.address_line2 },
    { label: 'City', value: organization.value.city },
    { label: 'State', value: organization.value.state },
    { label: 'Country', value: organization.value.country },
    { label: 'Postal code', value: organization.value.postal_code },
    { label: 'Phone', value: organization.value.phone },
    { label: 'Email', value: organization.value.email },
    { label: 'Website', value: organization.value.website },
    { label: 'Tax ID', value: organization.value.tax_id },
    { label: 'Created', value: formatDateTime(organization.value.created_at) },
    { label: 'Last updated', value: organization.value.updated_at ? formatDateTime(organization.value.updated_at) : null }
  ]
})
const organizationDetailsAccordion = [{
  label: 'Show organization details',
  icon: 'i-lucide-list',
  value: 'organization-details',
  content: 'Organization details'
}]
function formatDateTime(value: string) {
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Kolkata'
  }).format(parsed)
}
const { data: rawData, pending, error, refresh } = await useAsyncData('organization-workspace', async (_app, { signal }) => {
  const selectedTab = activeTab.value
  const endpoint = selectedTab === 'units' ? 'org/units' : selectedTab === 'departments' ? 'org/departments' : 'designations/'
  const result = await api.request<PaginatedResponse<Unit | Department | Designation>>(endpoint, {
    signal,
    query: {
      ...list.query.value,
      unit_id: selectedTab === 'departments' ? departmentUnit.value || undefined : undefined,
      is_active: activeStatusField.value !== 'ALL' ? activeStatusField.value === 'ACTIVE' : undefined
    }
  })
  return { ...result, units: selectedTab === 'units' ? result.items as Unit[] : [], departments: selectedTab === 'departments' ? result.items as Department[] : [], designations: selectedTab === 'designations' ? result.items as Designation[] : [] }
}, { watch: [activeTab, departmentUnit, unitStatus, departmentStatus, designationStatus, list.query] })
const data = useRetainedData(rawData)
function unitName(id: number) {
  return `Unit #${id}`
}
function formatUnitAddress(unit: Unit) {
  return [
    unit.address_line1,
    unit.address_line2,
    unit.city,
    unit.state,
    unit.postal_code,
    unit.country
  ].filter(Boolean).join(', ')
}
function departmentIsActive(department: Department) {
  return department.is_active && department.unit_is_active !== false
}
// Structure writes are ERP-owned: this page only reads and renders master data.
</script>

<template>
  <div class="people-page">
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(data)"
    />
    <header class="my-6">
      <div
        v-if="organization"
        class="organization-profile-card people-card workforce-panel"
      >
        <div class="organization-identity">
          <img
            v-if="organization.logo_url && !orgLogoBroken"
            :src="organization.logo_url"
            :alt="organization.name"
            class="organization-logo"
            @error="orgLogoBroken = true"
          >
          <span
            v-else
            class="organization-logo-fallback"
          >
            <UIcon
              name="i-lucide-building-2"
              class="size-6"
            />
          </span>
          <div class="organization-copy">
            <h1 class="organization-name">
              {{ organization.name }}
            </h1>
            <p class="organization-code">
              <span>Organization code</span>
              <span class="organization-code-value">{{ organization.short_name || 'Not assigned' }}</span>
            </p>
            <p class="organization-description">
              Company structure · Read-only ERP data
            </p>
          </div>
        </div>
        <div
          v-if="canEditDetails || canManageBranding"
          class="organization-actions"
        >
          <UButton
            v-if="canEditDetails"
            color="primary"
            variant="soft"
            icon="i-lucide-pencil"
            size="sm"
            @click="detailsModalOpen = true"
          >
            Edit details
          </UButton>
          <UButton
            v-if="canManageBranding"
            color="neutral"
            variant="outline"
            icon="i-lucide-image"
            size="sm"
            @click="openLogoModal"
          >
            {{ t('organization.branding.updateLogo') }}
          </UButton>
        </div>
      </div>
      <div
        v-else-if="organizationPending"
        class="organization-profile-card people-card workforce-panel"
        aria-label="Loading organization profile"
      >
        <USkeleton class="organization-logo-skeleton" />
        <div class="organization-copy grid min-w-0 gap-2">
          <USkeleton class="h-7 w-2/3" />
          <USkeleton class="h-4 w-1/3" />
        </div>
      </div>
      <UAlert
        v-else-if="organizationError"
        class="mt-3"
        color="warning"
        variant="soft"
        icon="i-lucide-circle-alert"
        title="Organization profile unavailable"
        description="The organization name and code could not be loaded."
        :actions="[{ label: 'Retry', onClick: () => refreshOrganization() }]"
      />
      <p class="mt-3 text-sm text-muted">
        Units, departments and designations are maintained in ERP.
      </p>
    </header>
    <section
      v-if="organization"
      class="people-card workforce-panel mt-5 p-3 sm:p-4"
      aria-label="Organization details"
    >
      <UAccordion
        :items="organizationDetailsAccordion"
        :ui="{ item: 'border-0', trigger: 'rounded-xl px-4 py-3', content: 'px-4', body: 'p-0 pb-1' }"
      >
        <template #content>
          <dl class="grid gap-x-8 gap-y-5 pb-2 pt-2 sm:grid-cols-2 xl:grid-cols-3">
            <div
              v-for="detail in organizationDetails"
              :key="detail.label"
              class="min-w-0 border-t border-[var(--people-border)] pt-3"
            >
              <dt class="text-xs font-semibold uppercase tracking-[0.08em] text-muted">
                {{ detail.label }}
              </dt>
              <dd class="mt-1 break-words text-sm font-medium">
                {{ detail.value || 'Not provided' }}
              </dd>
            </div>
          </dl>
        </template>
      </UAccordion>
    </section>
    <PageCategoryTabs
      :active="activeTab"
      label="Organization category"
    >
      <button
        v-for="tab in [{ key: 'units', label: 'Units', icon: 'i-lucide-building-2' }, { key: 'departments', label: 'Departments', icon: 'i-lucide-network' }, { key: 'designations', label: 'Designations', icon: 'i-lucide-badge' }]"
        :key="tab.key"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === tab.key ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === tab.key"
        @click="activeTab = tab.key as Tab"
      >
        <UIcon :name="tab.icon" />{{ tab.label }}
      </button>
    </PageCategoryTabs>
    <ListControls
      v-model:search="list.search.value"
      :active="activeCount > 0"
      :active-count="activeCount"
      :active-filters="activeFilterChips"
      :search-placeholder="`Search ${activeTab}`"
      @clear="list.clear"
    >
      <UFormField
        v-if="activeTab === 'departments'"
        label="Unit"
      >
        <RemoteSelect
          v-model="departmentUnit"
          endpoint="org/units"
          label="All units"
          clearable
        />
      </UFormField>
      <UFormField
        v-if="activeTab === 'units'"
        label="Status"
      >
        <USelect
          v-model="unitStatus"
          :items="statusOptions"
          class="w-full"
        />
      </UFormField>
      <UFormField
        v-else-if="activeTab === 'departments'"
        label="Status"
      >
        <USelect
          v-model="departmentStatus"
          :items="statusOptions"
          class="w-full"
        />
      </UFormField>
      <UFormField
        v-else
        label="Status"
      >
        <USelect
          v-model="designationStatus"
          :items="statusOptions"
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
      description="We couldn’t refresh these details right now. Please try again in a moment."
      :actions="[{ label: 'Refresh details', onClick: () => refresh() }]"
    />
    <section
      v-if="pending && !data"
      class="people-card workforce-panel mt-5 overflow-hidden"
    >
      <ListSkeleton
        variant="table"
        :count="6"
      />
    </section>
    <section
      v-else-if="activeTab === 'units'"
      class="people-card workforce-panel mt-5 overflow-hidden"
      :class="{ 'people-refetching': pending }"
    >
      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="item in data?.units"
          :key="item.id"
          class="p-4 mobile-record"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="flex min-w-0 items-center gap-3">
              <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--people-blue)]"><UIcon
                name="i-lucide-building-2"
                class="size-5"
              /></span>
              <div class="min-w-0">
                <h3 class="truncate font-semibold">
                  {{ item.name }}
                </h3>
                <p class="text-xs text-muted">
                  {{ item.code || 'No code' }}<span v-if="item.city"> · {{ item.city }}</span>
                </p>
              </div>
            </div>
            <UBadge
              :color="item.is_active ? 'success' : 'neutral'"
              variant="soft"
              size="sm"
            >
              {{ item.is_active ? 'Active' : 'Inactive' }}
            </UBadge>
          </div>
          <p
            v-if="formatUnitAddress(item)"
            class="mt-2.5 flex items-start gap-1.5 text-xs text-muted"
          >
            <UIcon
              name="i-lucide-map-pin"
              class="mt-0.5 size-3.5 shrink-0"
            />
            <span>{{ formatUnitAddress(item) }}</span>
          </p>
        </article>
      </div>
      <div class="hidden overflow-x-auto md:block">
        <table class="people-table min-w-[680px]">
          <thead>
            <tr>
              <ListSortableTh
                label="Unit"
                column="name"
                :sort="list.sort.value"
                @sort="list.setSort"
              />
              <th>Code</th>
              <th>City / Location</th>
              <th>Address</th>
              <th class="text-right">
                Status
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in data?.units"
              :key="item.id"
            >
              <td class="font-semibold">
                {{ item.name }}
              </td>
              <td class="text-muted">
                {{ item.code || '—' }}
              </td>
              <td>{{ [item.city, item.state].filter(Boolean).join(', ') || '—' }}</td>
              <td class="max-w-xs truncate text-muted">
                {{ formatUnitAddress(item) || '—' }}
              </td>
              <td class="text-right">
                <UBadge
                  :color="item.is_active ? 'success' : 'neutral'"
                  variant="soft"
                  size="sm"
                >
                  {{ item.is_active ? 'Active' : 'Inactive' }}
                </UBadge>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section
      v-else-if="activeTab === 'departments'"
      class="people-card workforce-panel mt-5 overflow-hidden"
      :class="{ 'people-refetching': pending }"
    >
      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="item in data?.departments"
          :key="item.id"
          class="flex items-center gap-4 p-4 mobile-record"
        >
          <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--people-mint)]"><UIcon name="i-lucide-network" /></span><div class="min-w-0 flex-1">
            <h3 class="break-words font-semibold">
              {{ item.name }}
            </h3><p class="mt-1 text-sm text-muted">
              {{ unitName(item.unit_id) }} · {{ item.code || 'No code' }}
            </p><p
              v-if="item.is_active && item.unit_is_active === false"
              class="mt-1 text-xs font-medium text-warning"
            >
              Parent unit inactive
            </p>
          </div><UBadge
            :color="departmentIsActive(item) ? 'success' : 'neutral'"
            variant="soft"
            :title="item.is_active && item.unit_is_active === false ? 'The parent unit is inactive' : undefined"
          >
            {{ departmentIsActive(item) ? 'Active' : 'Inactive' }}
          </UBadge>
        </article>
      </div>
      <div class="hidden overflow-x-auto md:block">
        <table class="people-table min-w-[640px]">
          <thead>
            <tr>
              <ListSortableTh
                label="Department"
                column="name"
                :sort="list.sort.value"
                @sort="list.setSort"
              />
              <th>Code</th>
              <th>Unit</th>
              <th>Notes</th>
              <th class="text-right">
                Status
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in data?.departments"
              :key="item.id"
            >
              <td class="font-semibold">
                {{ item.name }}
              </td>
              <td class="text-muted">
                {{ item.code || '—' }}
              </td>
              <td>{{ unitName(item.unit_id) }}</td>
              <td>
                <span
                  v-if="item.is_active && item.unit_is_active === false"
                  class="text-xs font-medium text-warning"
                >
                  Parent unit inactive
                </span>
                <span
                  v-else
                  class="text-xs text-muted"
                >—</span>
              </td>
              <td class="text-right">
                <UBadge
                  :color="departmentIsActive(item) ? 'success' : 'neutral'"
                  variant="soft"
                  size="sm"
                  :title="item.is_active && item.unit_is_active === false ? 'The parent unit is inactive' : undefined"
                >
                  {{ departmentIsActive(item) ? 'Active' : 'Inactive' }}
                </UBadge>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section
      v-else
      class="people-card workforce-panel mt-5 overflow-hidden"
      :class="{ 'people-refetching': pending }"
    >
      <div class="divide-y divide-[var(--people-border)] md:hidden">
        <article
          v-for="item in data?.designations"
          :key="item.id"
          class="p-4 mobile-record"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="flex min-w-0 items-center gap-3">
              <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--people-forest)]"><UIcon name="i-lucide-badge" /></span>
              <div class="min-w-0">
                <h3 class="truncate font-semibold">
                  {{ item.name }}
                </h3>
                <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                  {{ item.code || 'No code' }}
                </p>
              </div>
            </div>
            <UBadge
              :color="item.is_active ? 'success' : 'neutral'"
              variant="soft"
              size="sm"
            >
              {{ item.is_active ? 'Active' : 'Inactive' }}
            </UBadge>
          </div>
          <p class="mt-2.5 text-sm text-muted">
            {{ item.description || 'No description provided.' }}
          </p>
        </article>
      </div>
      <div class="hidden overflow-x-auto md:block">
        <table class="people-table min-w-[640px]">
          <thead>
            <tr>
              <ListSortableTh
                label="Designation"
                column="name"
                :sort="list.sort.value"
                @sort="list.setSort"
              />
              <th>Code</th>
              <th>Description</th>
              <th class="text-right">
                Status
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in data?.designations"
              :key="item.id"
            >
              <td class="font-semibold">
                {{ item.name }}
              </td>
              <td class="text-muted">
                {{ item.code || '—' }}
              </td>
              <td class="max-w-md truncate text-muted">
                {{ item.description || 'No description provided.' }}
              </td>
              <td class="text-right">
                <UBadge
                  :color="item.is_active ? 'success' : 'neutral'"
                  variant="soft"
                  size="sm"
                >
                  {{ item.is_active ? 'Active' : 'Inactive' }}
                </UBadge>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <ListEmptyState
      v-if="!pending && !error && !data?.total"
      title="No organization records found"
      description="Organization structure is synchronized from ERP."
      :filtered="activeCount > 0"
      @reset="list.clear"
    />
    <ListPagination
      v-if="data"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="data.total"
      :total-pages="data.total_pages"
      :loading="pending"
    />

    <OrganizationBrandingModal
      v-model:open="logoModalOpen"
      v-model:logo-input="logoInput"
      :organization-name="organization?.name || ''"
      :current-logo-url="organization?.logo_url"
      :saving="savingLogo"
      @save="saveLogo"
    />
    <OrganizationDetailsModal
      v-if="organization"
      v-model:open="detailsModalOpen"
      :organization="organization"
      :saving="savingDetails"
      @save="saveDetails"
    />
  </div>
</template>
