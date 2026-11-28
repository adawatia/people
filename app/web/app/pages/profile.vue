<script setup lang="ts">
import type { CurrentUser } from '#shared/types/auth'

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.profile') })
const auth = useAuth()
const api = useHrmsApi()
const { data: rawEmployee, pending, error, refresh } = useLazyAsyncData('profile-employee', () => auth.user.value?.employee_id ? api.request<Record<string, unknown>>(`employees/${auth.user.value.employee_id}`) : Promise.resolve(null), { watch: [() => auth.user.value?.employee_id] })
const employee = useRetainedData(rawEmployee)

const user = computed(() => auth.user.value as CurrentUser | null)
// Label from the business role + scope, so unit HR and organization HR are
// distinguishable. Display only — authorization always comes from the API.
const roleLabel = computed(() => {
  switch (user.value?.business_role) {
    case 'ORGANIZATION_OWNER': return t('profile.roles.organizationOwner')
    case 'HR_ADMIN': return user.value.scope_type === 'ORGANIZATION' ? t('profile.roles.hrAdminOrg') : t('profile.roles.hrAdminUnit')
    case 'DEPARTMENT_MANAGER': return t('profile.roles.departmentManager')
    default: return user.value?.is_superuser || user.value?.role === 'SUPER_ADMIN' ? t('profile.roles.superAdmin') : t('profile.roles.employee')
  }
})
const scopeLabel = computed(() => {
  const scope = user.value?.scope_type || 'SELF'
  return t(`profile.scopes.${scope}`)
})
const details = computed(() => [
  { label: t('profile.fields.fullName'), value: employee.value?.full_name || [user.value?.first_name, user.value?.last_name].filter(Boolean).join(' ') || user.value?.username },
  { label: t('profile.fields.employeeCode'), value: employee.value?.employee_code || user.value?.employee_code },
  { label: t('profile.fields.mobileNumber'), value: employee.value?.phone_number || user.value?.mobile_number },
  { label: t('profile.fields.officialEmail'), value: employee.value?.official_email || user.value?.email },
  { label: t('profile.fields.role'), value: roleLabel.value },
  { label: t('profile.fields.department'), value: employee.value?.department_name },
  { label: t('profile.fields.unit'), value: employee.value?.unit_name },
  { label: t('profile.fields.designation'), value: employee.value?.designation_name || employee.value?.designation }
])
</script>

<template>
  <div class="people-page mx-auto max-w-4xl">
    <div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ t('profile.title') }}
        </h1>
        <p class="mt-2 text-sm text-muted">
          {{ t('profile.subtitle') }}
        </p>
      </div>
      <UButton
        to="/settings"
        color="neutral"
        variant="soft"
        icon="i-lucide-lock-keyhole"
      >
        {{ t('profile.securitySettings') }}
      </UButton>
    </div>
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(employee)"
    />
    <UAlert
      v-if="error"
      :title="t('profile.loadError')"
      color="error"
      :actions="[{ label: t('profile.retry'), onClick: () => refresh() }]"
    />
    <section class="people-card mt-7 overflow-hidden">
      <div class="flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:p-7">
        <EmployeeAvatar
          :src="(typeof employee?.photo_url === 'string' ? employee.photo_url : null) || auth.user.value?.photo_url"
          :name="auth.displayName.value"
          size="3xl"
          class="shrink-0 ring-4 ring-[var(--people-forest)]"
        />
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-3">
            <h2 class="text-xl font-semibold">
              {{ auth.displayName.value }}
            </h2>
            <UBadge
              color="success"
              variant="soft"
              icon="i-lucide-circle-check"
            >
              {{ t('profile.activeAccount') }}
            </UBadge>
          </div>
          <p class="mt-1 text-sm text-muted">
            {{ roleLabel }} · {{ user?.username }}
          </p>
          <p class="mt-4 max-w-xl text-sm leading-6 text-muted">
            {{ t('profile.erpSyncHint') }}
          </p>
        </div>
      </div>
      <div class="grid border-t border-[var(--people-border)] sm:grid-cols-3">
        <div class="p-5 sm:border-r sm:border-[var(--people-border)]">
          <p class="text-xs font-medium text-muted">
            {{ t('profile.accountRole') }}
          </p>
          <p class="mt-1 text-sm font-semibold">
            {{ roleLabel }}
          </p>
        </div>
        <div class="border-t border-[var(--people-border)] p-5 sm:border-l-0 sm:border-t-0 sm:border-r sm:border-[var(--people-border)]">
          <p class="text-xs font-medium text-muted">
            {{ t('profile.fields.employeeCode') }}
          </p>
          <p class="mt-1 text-sm font-semibold">
            {{ employee?.employee_code || user?.employee_code || t('common.notAvailable') }}
          </p>
        </div>
        <div class="border-t border-[var(--people-border)] p-5 sm:border-l-0 sm:border-t-0">
          <p class="text-xs font-medium text-muted">
            {{ t('profile.accessScope') }}
          </p>
          <p class="mt-1 text-sm font-semibold">
            {{ scopeLabel }}
          </p>
        </div>
      </div>
    </section>
    <section class="people-card mt-6 overflow-hidden">
      <div class="border-b border-[var(--people-border)] p-5 sm:px-6">
        <h2 class="font-semibold">
          {{ t('profile.detailsHeading') }}
        </h2>
        <p class="mt-1 text-sm text-muted">
          {{ t('profile.detailsSubtitle') }}
        </p>
      </div>
      <div
        v-if="pending && !employee"
        class="grid gap-4 p-5 sm:grid-cols-2"
      >
        <USkeleton
          v-for="item in 8"
          :key="item"
          class="h-12"
        />
      </div>
      <div
        v-else
        class="grid gap-px bg-[var(--people-border)] sm:grid-cols-2"
      >
        <div
          v-for="item in details"
          :key="item.label"
          class="bg-default p-5"
        >
          <p class="text-xs font-medium text-muted">
            {{ item.label }}
          </p>
          <p class="mt-1 break-words text-sm font-semibold">
            {{ item.value || t('common.notAvailable') }}
          </p>
        </div>
      </div>
    </section>
  </div>
</template>
