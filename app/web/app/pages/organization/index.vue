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
const list = useListState({ tab: 'units', sort_order: 'asc' })
const activeTab = list.field('tab')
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
  const endpoint = activeTab.value === 'units' ? 'org/units' : activeTab.value === 'departments' ? 'org/departments' : 'designations/'
  const result = await api.request<PaginatedResponse<Unit | Department | Designation>>(endpoint, { signal, query: list.query.value })
  return { ...result, units: activeTab.value === 'units' ? result.items as Unit[] : [], departments: activeTab.value === 'departments' ? result.items as Department[] : [], designations: activeTab.value === 'designations' ? result.items as Designation[] : [] }
}, { watch: [activeTab, list.query] })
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
      <p class="text-xs font-semibold uppercase tracking-[0.12em] text-muted">
        Organization profile
      </p>
      <div
        v-if="organization"
        class="people-card workforce-panel mt-3 flex flex-wrap items-center justify-between gap-5 p-5 sm:p-6"
      >
        <div class="flex min-w-0 items-center gap-4">
          <img
            v-if="organization.logo_url && !orgLogoBroken"
            :src="organization.logo_url"
            :alt="organization.name"
            class="h-12 w-auto max-w-36 shrink-0 object-contain sm:h-14"
            @error="orgLogoBroken = true"
          >
          <span
            v-else
            class="grid size-12 shrink-0 place-items-center rounded-2xl border border-[var(--people-border)] bg-[var(--people-canvas)] text-[var(--people-blue-ink)] sm:size-14"
          >
            <UIcon
              name="i-lucide-building-2"
              class="size-6 sm:size-7"
            />
          </span>
          <div class="min-w-0">
            <h1 class="truncate text-2xl font-semibold sm:text-3xl">
              {{ organization.name }}
            </h1>
            <p class="mt-1 text-sm text-muted">
              Company structure · Read-only ERP data
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-3">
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
          <div class="shrink-0 rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] px-4 py-3">
            <p class="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">
              Organization code
            </p>
            <p class="mt-1 font-mono text-sm font-semibold text-[var(--people-text)]">
              {{ organization.short_name || 'Not assigned' }}
            </p>
          </div>
        </div>
      </div>
      <div
        v-else-if="organizationPending"
        class="people-card workforce-panel mt-3 flex items-center gap-4 p-5 sm:p-6"
        aria-label="Loading organization profile"
      >
        <USkeleton class="size-12 rounded-2xl sm:size-14" />
        <div class="grid min-w-0 flex-1 gap-2">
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
    <div
      data-page-tabs
      data-page-tabs-mobile-select
      class="mt-7 flex gap-2 overflow-x-auto border-b border-[var(--people-border)]"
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
    </div>
    <label class="mobile-tab-select">
      <span class="sr-only">Organization category</span>
      <select
        :value="activeTab"
        @change="activeTab = ($event.target as HTMLSelectElement).value as Tab"
      >
        <option value="units">Units</option>
        <option value="departments">Departments</option>
        <option value="designations">Designations</option>
      </select>
    </label>
    <ListControls
      v-model:search="list.search.value"
      v-model:sort-by="list.sortBy.value"
      v-model:sort-order="list.sortOrder.value"
      :active="list.active.value"
      :sorts="[{ label: 'Name', value: 'name' }, { label: 'Newest', value: 'id' }]"
      :search-placeholder="`Search ${activeTab}`"
      @clear="list.clear"
    />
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
    <ListSkeleton
      v-if="pending && !data"
      variant="cards"
      :count="6"
    />
    <section
      v-else-if="activeTab === 'units'"
      class="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3"
      :class="{ 'people-refetching': pending }"
    >
      <article
        v-for="item in data?.units"
        :key="item.id"
        class="people-card workforce-panel p-5 mobile-record"
      >
        <div class="flex items-start justify-between">
          <span class="grid size-11 place-items-center rounded-xl bg-[var(--people-blue)]"><UIcon
            name="i-lucide-building-2"
            class="size-5"
          /></span><UBadge
            :color="item.is_active ? 'success' : 'neutral'"
            variant="soft"
          >
            {{ item.is_active ? 'Active' : 'Inactive' }}
          </UBadge>
        </div>
        <h3 class="mt-5 text-lg font-semibold">
          {{ item.name }}
        </h3>
        <p class="mt-1 text-sm text-muted">
          {{ item.code || 'No code' }}<span v-if="item.city"> · {{ item.city }}</span>
        </p>
        <p
          v-if="formatUnitAddress(item)"
          class="mt-3 flex items-start gap-2 text-xs leading-relaxed text-muted"
        >
          <UIcon
            name="i-lucide-map-pin"
            class="mt-0.5 size-3.5 shrink-0"
          />
          <span>{{ formatUnitAddress(item) }}</span>
        </p>
        <div class="mt-5 flex items-center gap-2 text-sm text-muted">
          <UIcon name="i-lucide-network" />Unit
        </div>
      </article>
    </section>
    <section
      v-else-if="activeTab === 'departments'"
      class="people-card workforce-panel mt-5 overflow-hidden"
    >
      <div class="divide-y divide-[var(--people-border)]">
        <article
          v-for="item in data?.departments"
          :key="item.id"
          class="flex items-center gap-4 p-5 sm:px-6 mobile-record"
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
    </section>
    <section
      v-else
      class="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3"
    >
      <article
        v-for="item in data?.designations"
        :key="item.id"
        class="people-card workforce-panel p-5 mobile-record"
      >
        <div class="flex items-start justify-between">
          <span class="grid size-10 place-items-center rounded-xl bg-[var(--people-forest)]"><UIcon name="i-lucide-badge" /></span><UBadge
            :color="item.is_active ? 'success' : 'neutral'"
            variant="soft"
          >
            {{ item.is_active ? 'Active' : 'Inactive' }}
          </UBadge>
        </div><h3 class="mt-5 font-semibold">
          {{ item.name }}
        </h3><p class="mt-1 text-xs font-semibold uppercase tracking-wide text-muted">
          {{ item.code || 'No code' }}
        </p><p class="mt-3 text-sm text-muted">
          {{ item.description || 'No description provided.' }}
        </p><p class="mt-4 flex items-center justify-end gap-2 text-xs text-muted">
          <UIcon name="i-lucide-refresh-cw" />Managed by ERP
        </p>
      </article>
    </section>
    <ListEmptyState
      v-if="!pending && !error && !data?.total"
      title="No organization records found"
      description="Organization structure is synchronized from ERP."
      :filtered="list.active.value"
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
