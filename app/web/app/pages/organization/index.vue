<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { Department, Designation, Organization, Unit } from '#shared/types/organization'

type Tab = 'units' | 'departments' | 'designations'
const { t, locale } = useI18n()
useSeoMeta({ title: () => t('nav.organization') })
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

const logoModalOpen = ref(false)
const logoInput = ref('')
const savingLogo = ref(false)
const orgLogoBroken = ref(false)
const logoPreviewBroken = ref(false)
const logoPreviewSrc = computed(() => {
  const trimmed = logoInput.value.trim()
  if (!trimmed) return null
  if (/^https:\/\/.+/i.test(trimmed)) return trimmed
  if (/^\/(?!\/)/.test(trimmed)) return trimmed
  if (/^data:image\/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=\s]+$/i.test(trimmed)) return trimmed
  return null
})
watch(() => organization.value?.logo_url, () => {
  orgLogoBroken.value = false
})
watch(logoPreviewSrc, () => {
  logoPreviewBroken.value = false
})

function openLogoModal() {
  logoInput.value = organization.value?.logo_url || ''
  logoPreviewBroken.value = false
  logoModalOpen.value = true
}

function handleLogoFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    toast.add({ title: t('organization.branding.invalidFileType'), color: 'warning' })
    input.value = ''
    return
  }
  if (file.size > 250 * 1024) {
    toast.add({ title: t('organization.branding.fileTooLarge'), color: 'warning' })
    input.value = ''
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    if (typeof reader.result === 'string') {
      logoInput.value = reader.result
    }
    input.value = ''
  }
  reader.readAsDataURL(file)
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
    { label: t('organization.fields.name'), value: organization.value.name },
    { label: t('organization.fields.code'), value: organization.value.short_name },
    { label: 'ERP ID', value: organization.value.erp_id },
    { label: t('organization.fields.industry'), value: organization.value.industry },
    { label: t('organization.fields.addressLine1'), value: organization.value.address_line1 },
    { label: t('organization.fields.addressLine2'), value: organization.value.address_line2 },
    { label: t('organization.fields.city'), value: organization.value.city },
    { label: t('organization.fields.state'), value: organization.value.state },
    { label: t('organization.fields.country'), value: organization.value.country },
    { label: t('organization.fields.postalCode'), value: organization.value.postal_code },
    { label: t('organization.fields.phone'), value: organization.value.phone },
    { label: t('organization.fields.email'), value: organization.value.email },
    { label: t('organization.fields.website'), value: organization.value.website },
    { label: t('organization.fields.taxId'), value: organization.value.tax_id },
    { label: t('organization.fields.created'), value: formatDateTime(organization.value.created_at) },
    { label: t('organization.fields.updated'), value: organization.value.updated_at ? formatDateTime(organization.value.updated_at) : null }
  ]
})
const organizationDetailsAccordion = computed(() => [{
  label: t('organization.showDetails'),
  icon: 'i-lucide-list',
  value: 'organization-details',
  content: t('organization.detailsAria')
}])
function formatDateTime(value: string) {
  return new Intl.DateTimeFormat(locale.value === 'hi' ? 'hi-IN' : 'en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Kolkata'
  }).format(new Date(value))
}
const { data: rawData, pending, error, refresh } = await useAsyncData('organization-workspace', async (_app, { signal }) => {
  const endpoint = activeTab.value === 'units' ? 'org/units' : activeTab.value === 'departments' ? 'org/departments' : 'designations/'
  const result = await api.request<PaginatedResponse<Unit | Department | Designation>>(endpoint, { signal, query: list.query.value })
  return { ...result, units: activeTab.value === 'units' ? result.items as Unit[] : [], departments: activeTab.value === 'departments' ? result.items as Department[] : [], designations: activeTab.value === 'designations' ? result.items as Designation[] : [] }
}, { watch: [activeTab, list.query] })
const data = useRetainedData(rawData)
function unitName(id: number) {
  return t('organization.unitFallback', { id })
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
        {{ t('organization.profileEyebrow') }}
      </p>
      <div
        v-if="organization"
        class="people-card mt-3 flex flex-wrap items-center justify-between gap-5 p-5 sm:p-6"
      >
        <div class="flex min-w-0 items-center gap-4">
          <span class="grid size-12 shrink-0 place-items-center overflow-hidden rounded-2xl border border-[var(--people-border)] bg-[var(--people-canvas)] text-[var(--people-lavender-ink)] sm:size-14">
            <img
              v-if="organization.logo_url && !orgLogoBroken"
              :src="organization.logo_url"
              :alt="organization.name"
              class="size-full object-contain p-1.5"
              @error="orgLogoBroken = true"
            >
            <UIcon
              v-else
              name="i-lucide-building-2"
              class="size-6 sm:size-7"
            />
          </span>
          <div class="min-w-0">
            <h1 class="truncate text-2xl font-semibold sm:text-3xl">
              {{ organization.name }}
            </h1>
            <p class="mt-1 text-sm text-muted">
              {{ t('organization.subtitle') }}
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-3">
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
              {{ t('organization.fields.code') }}
            </p>
            <p class="mt-1 font-mono text-sm font-semibold text-[var(--people-text)]">
              {{ organization.short_name || t('organization.notAssigned') }}
            </p>
          </div>
        </div>
      </div>
      <div
        v-else-if="organizationPending"
        class="people-card mt-3 flex items-center gap-4 p-5 sm:p-6"
        :aria-label="t('organization.loadingProfileAria')"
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
        :title="t('organization.profileUnavailableTitle')"
        :description="t('organization.profileUnavailableDesc')"
        :actions="[{ label: t('common.retry'), onClick: () => refreshOrganization() }]"
      />
      <p class="mt-3 text-sm text-muted">
        {{ t('organization.erpMaintainedNote') }}
      </p>
    </header>
    <section
      v-if="organization"
      class="people-card mt-5 p-3 sm:p-4"
      :aria-label="t('organization.detailsAria')"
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
                {{ detail.value || t('organization.notProvided') }}
              </dd>
            </div>
          </dl>
        </template>
      </UAccordion>
    </section>
    <div
      data-page-tabs
      class="mt-7 flex gap-2 overflow-x-auto border-b border-[var(--people-border)]"
    >
      <button
        v-for="tab in [{ key: 'units', label: t('workflows.fields.units'), icon: 'i-lucide-building-2' }, { key: 'departments', label: t('workflows.fields.departments'), icon: 'i-lucide-network' }, { key: 'designations', label: t('dashboard.stats.designations'), icon: 'i-lucide-badge' }]"
        :key="tab.key"
        class="flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-semibold"
        :class="activeTab === tab.key ? 'border-primary text-primary' : 'border-transparent text-muted'"
        :aria-pressed="activeTab === tab.key"
        @click="activeTab = tab.key as Tab"
      >
        <UIcon :name="tab.icon" />{{ tab.label }}
      </button>
    </div>
    <ListControls
      v-model:search="list.search.value"
      v-model:sort-by="list.sortBy.value"
      v-model:sort-order="list.sortOrder.value"
      :active="list.active.value"
      :sorts="[{ label: t('reports.sorts.name'), value: 'name' }, { label: t('common.newest'), value: 'id' }]"
      :search-placeholder="t(`organization.searchPlaceholder.${activeTab}`)"
      @clear="list.clear"
    />
    <UAlert
      v-if="error"
      class="mt-5"
      color="warning"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('common.updatesLoadErrorTitle')"
      :description="t('organization.detailsLoadErrorDesc')"
      :actions="[{ label: t('organization.refreshDetails'), onClick: () => refresh() }]"
    />
    <div
      v-if="pending && !data"
      class="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3"
    >
      <USkeleton
        v-for="i in 6"
        :key="i"
        class="h-40 rounded-2xl"
      />
    </div>
    <section
      v-else-if="activeTab === 'units'"
      class="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3"
    >
      <article
        v-for="item in data?.units"
        :key="item.id"
        class="people-card p-5"
      >
        <div class="flex items-start justify-between">
          <span class="grid size-11 place-items-center rounded-xl bg-[var(--people-blue)]"><UIcon
            name="i-lucide-building-2"
            class="size-5"
          /></span><UBadge
            :color="item.is_active ? 'success' : 'neutral'"
            variant="soft"
          >
            {{ item.is_active ? t('workflow.status.ACTIVE') : t('workflow.status.INACTIVE') }}
          </UBadge>
        </div><h3 class="mt-5 text-lg font-semibold">
          {{ item.name }}
        </h3><p class="mt-1 text-sm text-muted">
          {{ item.code || t('common.noCode') }}<span v-if="item.city"> · {{ item.city }}</span>
        </p><div class="mt-5 flex items-center gap-2 text-sm text-muted">
          <UIcon name="i-lucide-network" />{{ t('workflows.fields.unit') }}
        </div>
      </article>
    </section>
    <section
      v-else-if="activeTab === 'departments'"
      class="people-card mt-5 overflow-hidden"
    >
      <div class="divide-y divide-[var(--people-border)]">
        <article
          v-for="item in data?.departments"
          :key="item.id"
          class="flex items-center gap-4 p-5 sm:px-6"
        >
          <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--people-mint)]"><UIcon name="i-lucide-network" /></span><div class="min-w-0 flex-1">
            <h3 class="break-words font-semibold">
              {{ item.name }}
            </h3><p class="mt-1 text-sm text-muted">
              {{ unitName(item.unit_id) }} · {{ item.code || t('common.noCode') }}
            </p><p
              v-if="item.is_active && item.unit_is_active === false"
              class="mt-1 text-xs font-medium text-warning"
            >
              {{ t('organization.parentUnitInactive') }}
            </p>
          </div><UBadge
            :color="departmentIsActive(item) ? 'success' : 'neutral'"
            variant="soft"
            :title="item.is_active && item.unit_is_active === false ? t('organization.parentUnitInactiveTooltip') : undefined"
          >
            {{ departmentIsActive(item) ? t('workflow.status.ACTIVE') : t('workflow.status.INACTIVE') }}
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
        class="people-card p-5"
      >
        <div class="flex items-start justify-between">
          <span class="grid size-10 place-items-center rounded-xl bg-[var(--people-forest)]"><UIcon name="i-lucide-badge" /></span><UBadge
            :color="item.is_active ? 'success' : 'neutral'"
            variant="soft"
          >
            {{ item.is_active ? t('workflow.status.ACTIVE') : t('workflow.status.INACTIVE') }}
          </UBadge>
        </div><h3 class="mt-5 font-semibold">
          {{ item.name }}
        </h3><p class="mt-1 text-xs font-semibold uppercase tracking-wide text-muted">
          {{ item.code || t('common.noCode') }}
        </p><p class="mt-3 text-sm text-muted">
          {{ item.description || t('organization.noDescription') }}
        </p><p class="mt-4 flex items-center justify-end gap-2 text-xs text-muted">
          <UIcon name="i-lucide-refresh-cw" />{{ t('organization.managedByErp') }}
        </p>
      </article>
    </section>
    <ListEmptyState
      v-if="!pending && !error && !data?.total"
      :title="t('organization.emptyTitle')"
      :description="t('organization.emptyDesc')"
      :filtered="list.active.value"
      @reset="list.clear"
    />
    <ListPagination
      v-if="data"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="data.total"
      :loading="pending"
    />

    <UModal
      v-model:open="logoModalOpen"
      :title="t('organization.branding.modalTitle')"
      :description="t('organization.branding.modalDescription')"
    >
      <template #body>
        <div class="space-y-4">
          <div class="flex items-center gap-3 rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-3.5">
            <span class="grid size-12 shrink-0 place-items-center overflow-hidden rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] text-primary">
              <img
                v-if="logoPreviewSrc && !logoPreviewBroken"
                :src="logoPreviewSrc"
                :alt="organization?.name || 'Company logo'"
                class="size-full object-contain p-1"
                @error="logoPreviewBroken = true"
              >
              <UIcon
                v-else
                name="i-lucide-building-2"
                class="size-5"
              />
            </span>
            <div class="min-w-0">
              <p class="text-xs font-medium text-muted">
                {{ t('organization.branding.previewLabel') }}
              </p>
              <p class="truncate text-sm font-semibold">
                {{ organization?.name }}
              </p>
            </div>
          </div>

          <UFormField :label="t('organization.branding.uploadLabel')">
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              class="block w-full cursor-pointer rounded-lg border border-[var(--people-border)] bg-[var(--people-canvas)] px-3 py-2 text-xs text-muted file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-primary file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white"
              @change="handleLogoFileChange"
            >
          </UFormField>

          <UFormField :label="t('organization.branding.urlLabel')">
            <UInput
              v-model="logoInput"
              :placeholder="t('organization.branding.urlPlaceholder')"
              class="w-full"
            />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full flex-wrap items-center justify-between gap-2">
          <UButton
            v-if="organization?.logo_url"
            color="error"
            variant="ghost"
            icon="i-lucide-trash-2"
            :disabled="savingLogo"
            @click="saveLogo(null)"
          >
            {{ t('organization.branding.removeLogo') }}
          </UButton>
          <span v-else />
          <div class="flex gap-2">
            <UButton
              color="neutral"
              variant="ghost"
              @click="logoModalOpen = false"
            >
              {{ t('common.cancel') }}
            </UButton>
            <UButton
              icon="i-lucide-check"
              :loading="savingLogo"
              :disabled="savingLogo"
              @click="saveLogo(logoInput)"
            >
              {{ t('organization.branding.saveLogo') }}
            </UButton>
          </div>
        </div>
      </template>
    </UModal>
  </div>
</template>
