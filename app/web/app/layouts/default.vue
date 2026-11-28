<script setup lang="ts">
import { mobileTabPaths, WORKSPACES, type Workspace } from '~/composables/useWorkspace'
/**
 * Application shell: sidebar navigation, top bar and content slot.
 *
 * Navigation is grouped by the active workspace and filtered by permissions.
 * Items without permission codes are shared/self-service pages. Technical
 * admins (superuser) get a dedicated technical workspace.
 *
 * The gate is presentation only — every endpoint re-checks permission and row
 * scope, so a hidden link is convenience, never security.
 */
interface NavItem { label: string, icon: string, to: string, iconTone?: string, permissions?: string[] }
const route = useRoute()
const auth = useAuth()
const api = useHrmsApi()
const workspace = useWorkspace()
const { t, locale, setLocale } = useI18n()
const availableWorkspaces = workspace.available
const currentWorkspace = workspace.current
const workspaceDefinition = computed(() => workspace.definition.value || WORKSPACES[0]!)
const sidebarCollapsed = useCookie<boolean>('people_sidebar_collapsed', { default: () => false, maxAge: 60 * 60 * 24 * 365, sameSite: 'lax' })
const signingOut = ref(false)
const toast = useToast()
const workspaceLabel = (key: Workspace) => t(`workspaces.${key}.label`)
const collapsedWorkspaceItems = computed(() => availableWorkspaces.value.map(key => ({
  label: workspaceLabel(key),
  icon: WORKSPACES.find(item => item.key === key)?.icon,
  trailingIcon: key === currentWorkspace.value ? 'i-lucide-check' : undefined,
  onSelect: () => workspace.select(key)
})))
const languageMenuItems = computed(() => [
  { label: 'English', icon: locale.value === 'en' ? 'i-lucide-check' : undefined, onSelect: () => setLocale('en') },
  { label: 'हिन्दी (Hindi)', icon: locale.value === 'hi' ? 'i-lucide-check' : undefined, onSelect: () => setLocale('hi') }
])
async function signOut() {
  if (signingOut.value) return
  signingOut.value = true
  try {
    await auth.logout()
  } catch {
    toast.add({ title: 'Could not sign out', description: 'Please try again.', color: 'error' })
  } finally {
    signingOut.value = false
  }
}
const mobileOpen = ref(false)
const mobileGroup = ref('More')
const globalSearchOpen = ref(false)
const globalSearchQuery = ref('')
const isTechnicalAdmin = computed(() => Boolean(auth.user.value?.is_superuser))
const { branding: orgBranding, refreshBranding } = useOrgBranding()
const organizationName = computed(() => orgBranding.value.name)
const organizationLogo = computed(() => orgBranding.value.logoUrl)
const companyInitials = computed(() => {
  const words = organizationName.value.trim().split(/\s+/).filter(Boolean)
  if (!words.length) return ''
  if (words.length === 1) return words[0]!.slice(0, 2).toUpperCase()
  return `${words[0]![0] || ''}${words[1]![0] || ''}`.toUpperCase()
})
const companyLogoBroken = ref(false)
watch(organizationLogo, () => {
  companyLogoBroken.value = false
})
const assignedApprovalCount = ref(0)
const navByWorkspace = computed<Record<string, NavItem[]>>(() => ({
  MY: [
    { label: t('nav.dashboard'), icon: 'i-lucide-layout-dashboard', to: '/', iconTone: 'people-icon--blue' },
    ...(assignedApprovalCount.value > 0
      ? [{ label: t('nav.approvals'), icon: 'i-lucide-clipboard-check', to: '/approvals', iconTone: 'people-icon--rose' }]
      : []),
    { label: t('nav.attendance'), icon: 'i-lucide-calendar-check-2', to: '/attendance', iconTone: 'people-icon--blue' },
    { label: t('nav.leave'), icon: 'i-lucide-calendar-days', to: '/leaves', iconTone: 'people-icon--forest' },
    { label: t('nav.workArrangements'), icon: 'i-lucide-briefcase-business', to: '/work-arrangements', iconTone: 'people-icon--peach' },
    { label: t('nav.overtime'), icon: 'i-lucide-timer', to: '/overtime', iconTone: 'people-icon--yellow' },
    { label: t('nav.shifts'), icon: 'i-lucide-clock-3', to: '/shifts', iconTone: 'people-icon--blue' },
    { label: t('nav.holidays'), icon: 'i-lucide-calendar-heart', to: '/holidays', iconTone: 'people-icon--forest' }
  ],
  TEAM: [
    { label: t('nav.dashboard'), icon: 'i-lucide-layout-dashboard', to: '/', iconTone: 'people-icon--blue' },
    { label: t('nav.employees'), icon: 'i-lucide-users-round', to: '/employees', iconTone: 'people-icon--mint', permissions: ['employee.view'] },
    { label: t('nav.attendance'), icon: 'i-lucide-calendar-check-2', to: '/attendance', iconTone: 'people-icon--blue', permissions: ['attendance.view_department'] },
    { label: t('nav.leaveApprovals'), icon: 'i-lucide-calendar-days', to: '/leaves', iconTone: 'people-icon--forest', permissions: ['leave.approve'] },
    { label: t('nav.workArrangements'), icon: 'i-lucide-briefcase-business', to: '/work-arrangements', iconTone: 'people-icon--peach', permissions: ['work_arrangement.approve'] },
    { label: t('nav.overtime'), icon: 'i-lucide-timer', to: '/overtime', iconTone: 'people-icon--yellow', permissions: ['overtime.view_department'] },
    { label: t('nav.approvals'), icon: 'i-lucide-clipboard-check', to: '/approvals', iconTone: 'people-icon--rose', permissions: ['leave.approve', 'work_arrangement.approve', 'overtime.approve'] },
    { label: t('nav.shifts'), icon: 'i-lucide-clock-3', to: '/shifts', iconTone: 'people-icon--blue', permissions: ['shift.view_self'] },
    { label: t('nav.reports'), icon: 'i-lucide-chart-no-axes-combined', to: '/reports', iconTone: 'people-icon--yellow', permissions: ['reports.attendance', 'reports.leave'] }
  ],
  HR: [
    { label: t('nav.dashboard'), icon: 'i-lucide-layout-dashboard', to: '/', iconTone: 'people-icon--blue' },
    { label: t('nav.employees'), icon: 'i-lucide-users-round', to: '/employees', iconTone: 'people-icon--mint', permissions: ['employee.view'] },
    { label: t('nav.attendance'), icon: 'i-lucide-calendar-check-2', to: '/attendance', iconTone: 'people-icon--blue', permissions: ['attendance.view', 'attendance.view_unit', 'attendance.process'] },
    { label: t('nav.leaveManagement'), icon: 'i-lucide-calendar-days', to: '/leaves', iconTone: 'people-icon--forest', permissions: ['leave.manage', 'leave.approve'] },
    { label: t('nav.workArrangements'), icon: 'i-lucide-briefcase-business', to: '/work-arrangements', iconTone: 'people-icon--peach', permissions: ['work_arrangement.manage', 'work_arrangement.approve'] },
    { label: t('nav.overtime'), icon: 'i-lucide-timer', to: '/overtime', iconTone: 'people-icon--yellow', permissions: ['overtime.view_department', 'overtime.approve'] },
    { label: t('nav.approvals'), icon: 'i-lucide-clipboard-check', to: '/approvals', iconTone: 'people-icon--rose', permissions: ['leave.approve', 'work_arrangement.approve', 'overtime.approve'] },
    { label: t('nav.shifts'), icon: 'i-lucide-clock-3', to: '/shifts', iconTone: 'people-icon--blue', permissions: ['shift.assign', 'shift.update'] },
    { label: t('nav.holidays'), icon: 'i-lucide-calendar-heart', to: '/holidays', iconTone: 'people-icon--forest' },
    { label: t('nav.organization'), icon: 'i-lucide-building-2', to: '/organization', iconTone: 'people-icon--mint', permissions: ['designation.view', 'employee.view'] },
    { label: t('nav.workflows'), icon: 'i-lucide-git-branch', to: '/workflows', iconTone: 'people-icon--forest', permissions: ['workflow.manage'] },
    { label: t('nav.reports'), icon: 'i-lucide-chart-no-axes-combined', to: '/reports', iconTone: 'people-icon--yellow', permissions: ['reports.view', 'reports.attendance', 'reports.leave'] }
  ],
  EXECUTIVE: [
    { label: t('nav.dashboard'), icon: 'i-lucide-layout-dashboard', to: '/', iconTone: 'people-icon--blue', permissions: ['dashboard.view_organization'] },
    { label: t('nav.reports'), icon: 'i-lucide-chart-no-axes-combined', to: '/reports', iconTone: 'people-icon--yellow', permissions: ['reports.view', 'reports.attendance', 'reports.leave'] },
    { label: t('nav.organization'), icon: 'i-lucide-building-2', to: '/organization', iconTone: 'people-icon--mint', permissions: ['employee.view'] }
  ],
  TECHNICAL: [
    { label: t('nav.dashboard'), icon: 'i-lucide-layout-dashboard', to: '/', iconTone: 'people-icon--blue' },
    { label: t('nav.organization'), icon: 'i-lucide-building-2', to: '/organization', iconTone: 'people-icon--mint' }
  ]
}))
const visibleItems = computed(() => (navByWorkspace.value[workspace.current.value] || []).filter(item => !item.permissions || item.permissions.some(auth.hasPermission)))
const navSections = computed(() => {
  const groups = new Map<string, NavItem[]>()
  for (const item of visibleItems.value) {
    let group: string
    if (workspace.current.value === 'MY') group = t('navGroups.myWork')
    else if (workspace.current.value === 'TEAM') {
      group = item.to === '/' ? t('navGroups.overview') : ['/employees', '/attendance'].includes(item.to) ? t('navGroups.team') : ['/leaves', '/work-arrangements', '/approvals'].includes(item.to) ? t('navGroups.requestsApprovals') : t('navGroups.insights')
    } else if (workspace.current.value === 'HR') {
      group = item.to === '/' ? t('navGroups.overview') : ['/employees', '/attendance'].includes(item.to) ? t('navGroups.workforce') : ['/leaves', '/work-arrangements', '/approvals'].includes(item.to) ? t('navGroups.requestsApprovals') : item.to === '/overtime' ? t('navGroups.timeCompensation') : ['/shifts', '/holidays', '/organization', '/workflows'].includes(item.to) ? t('navGroups.organization') : t('navGroups.insights')
    } else if (workspace.current.value === 'EXECUTIVE') group = item.to === '/' ? t('navGroups.overview') : t('navGroups.insights')
    else group = t('navGroups.administration')

    const items = groups.get(group) || []
    items.push(item)
    groups.set(group, items)
  }
  return Array.from(groups, ([label, items]) => ({ label, items }))
})
const accountItems = computed<NavItem[]>(() => [
  { label: t('nav.profile'), icon: 'i-lucide-user-round', to: '/profile' },
  { label: t('nav.settings'), icon: 'i-lucide-settings', to: '/settings' },
  { label: t('nav.notifications'), icon: 'i-lucide-bell', to: '/notifications' },
  { label: t('nav.help'), icon: 'i-lucide-circle-help', to: '/help' }
])
const globalSearchItems = computed(() => {
  const items = [...visibleItems.value, ...accountItems.value]
    .filter(item => workspace.canVisit(item.to))
    .map(item => item.to === '/settings' && isTechnicalAdmin.value ? { ...item, label: t('nav.systemAdministration') } : item)
  return Array.from(new Map(items.map(item => [item.to, item])).values())
})
const globalSearchResults = computed(() => {
  const query = globalSearchQuery.value.trim().toLocaleLowerCase()
  if (!query) return globalSearchItems.value
  return globalSearchItems.value.filter(item => item.label.toLocaleLowerCase().includes(query))
})
const mobileDestinations = computed(() => [...visibleItems.value, ...accountItems.value].map(item => item.to === '/settings' && isTechnicalAdmin.value
  ? { ...item, label: t('nav.systemAdministration'), icon: 'i-lucide-shield-check' }
  : item))
// Home, Workspace and More occupy three of the five bar slots; the promoted role
// destinations take the rest. Everything else stays in the More drawer, so a
// page is never listed in both places.
const mobileTabs = computed(() => mobileTabPaths(currentWorkspace.value, availableWorkspaces.value.length > 1)
  .map(path => mobileDestinations.value.find(item => item.to === path))
  .filter((item): item is NavItem => Boolean(item && workspace.canVisit(item.to))))
const mobileTabSet = computed(() => new Set(mobileTabs.value.map(item => item.to)))
const mobileSheetItems = computed(() => {
  const seen = new Set<string>()
  return [...visibleItems.value, ...accountItems.value]
    .filter(item => item.to !== '/' && !mobileTabSet.value.has(item.to))
    .filter((item) => {
      if (seen.has(item.to)) return false
      seen.add(item.to)
      return true
    })
})
function openMobileGroup(label: string) {
  mobileGroup.value = label
  mobileOpen.value = true
}
function openGlobalSearch() {
  globalSearchQuery.value = ''
  globalSearchOpen.value = true
}
async function visitSearchResult(item: NavItem) {
  globalSearchOpen.value = false
  globalSearchQuery.value = ''
  await navigateTo(workspace.link(item.to))
}
async function changeWorkspace(event: Event) {
  const next = (event.target as HTMLSelectElement).value as Workspace
  await workspace.select(next)
}
watch(() => route.fullPath, () => {
  // Navigating should always collapse the mobile drawer.
  mobileOpen.value = false
  globalSearchOpen.value = false
})
onMounted(() => {
  void refreshBranding()
  if (!isTechnicalAdmin.value && auth.user.value?.employee_id) {
    api.request<{ total: number }>('approval-flows/my-pending-counts')
      .then((counts) => { assignedApprovalCount.value = counts.total || 0 })
      .catch(() => { assignedApprovalCount.value = 0 })
  }

  const desktop = window.matchMedia('(min-width: 1024px)')
  const closeOnDesktop = () => {
    if (desktop.matches) mobileOpen.value = false
  }
  const openSearchShortcut = (event: KeyboardEvent) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLocaleLowerCase() === 'k') {
      event.preventDefault()
      openGlobalSearch()
    }
  }
  desktop.addEventListener('change', closeOnDesktop)
  window.addEventListener('keydown', openSearchShortcut)
  onBeforeUnmount(() => {
    desktop.removeEventListener('change', closeOnDesktop)
    window.removeEventListener('keydown', openSearchShortcut)
  })
})
</script>

<template>
  <div
    class="platform-shell"
    :class="{ 'platform-shell--collapsed': sidebarCollapsed }"
  >
    <a
      href="#platform-content"
      class="platform-skip-link"
    >{{ t('shell.skipToContent') }}</a>
    <aside
      class="platform-sidebar"
      aria-label="Workspace sidebar"
    >
      <div class="platform-sidebar-heading">
        <NuxtLink
          :to="workspace.link('/')"
          class="platform-brand-link"
          :aria-label="organizationName ? `${organizationName} — workspace` : 'Company workspace'"
        >
          <span class="platform-company-badge">
            <img
              v-if="organizationLogo && !companyLogoBroken"
              :src="organizationLogo"
              :alt="organizationName || 'Company logo'"
              class="platform-company-logo"
              @error="companyLogoBroken = true"
            >
            <span
              v-else-if="companyInitials"
              class="text-xs font-bold tracking-tight"
            >{{ companyInitials }}</span>
            <UIcon
              v-else
              name="i-lucide-building-2"
              class="size-4"
            />
          </span>
          <span
            v-if="!sidebarCollapsed"
            class="platform-organization-name"
          >{{ organizationName || t('nav.organization') }}</span>
        </NuxtLink>
      </div>
      <div
        v-if="availableWorkspaces.length > 1"
        class="platform-workspace"
      >
        <UDropdownMenu
          v-if="sidebarCollapsed"
          :items="collapsedWorkspaceItems"
          :content="{ side: 'right', align: 'start' }"
        >
          <UButton
            :icon="workspaceDefinition.icon"
            color="neutral"
            variant="ghost"
            class="platform-icon-button"
            :aria-label="`Switch workspace: ${workspaceDefinition.label}`"
            :title="workspaceDefinition.label"
          />
        </UDropdownMenu>
        <template v-else>
          <label
            for="workspace-switcher"
            class="platform-workspace-label"
          >{{ t('shell.workspace') }}</label>
          <div class="platform-workspace-select">
            <select
              id="workspace-switcher"
              :value="currentWorkspace"
              @change="changeWorkspace"
            >
              <option
                v-for="item in availableWorkspaces"
                :key="item"
                :value="item"
              >
                {{ workspaceLabel(item) }}
              </option>
            </select>
            <UIcon
              name="i-lucide-chevron-down"
              class="size-4"
            />
          </div>
        </template>
      </div>
      <nav
        id="platform-primary-nav"
        class="platform-nav"
        aria-label="Primary navigation"
      >
        <section
          v-for="section in navSections"
          :key="section.label"
          :aria-label="`${section.label} navigation`"
          class="platform-nav-group"
        >
          <h2>{{ section.label }}</h2>
          <NuxtLink
            v-for="item in section.items"
            :key="item.to"
            :to="workspace.link(item.to)"
            class="platform-nav-link"
            :aria-label="item.label"
            :title="sidebarCollapsed ? item.label : undefined"
            :aria-current="route.path === item.to || (item.to !== '/' && route.path.startsWith(`${item.to}/`)) ? 'page' : undefined"
          >
            <UIcon
              :name="item.icon"
              class="size-5 shrink-0"
            />
            <span class="platform-nav-label">{{ item.label }}</span>
          </NuxtLink>
        </section>
        <NuxtLink
          v-if="isTechnicalAdmin"
          to="/settings"
          class="platform-nav-link"
          :aria-label="t('nav.systemAdministration')"
          :title="sidebarCollapsed ? t('nav.systemAdministration') : undefined"
          :aria-current="route.path === '/settings' ? 'page' : undefined"
        >
          <UIcon
            name="i-lucide-shield-check"
            class="size-5 shrink-0"
          />
          <span class="platform-nav-label">{{ t('nav.systemAdministration') }}</span>
        </NuxtLink>
      </nav>
      <div class="platform-account">
        <div class="platform-account-actions">
          <UTooltip
            v-if="!isTechnicalAdmin"
            :text="t('nav.settings')"
          >
            <UButton
              to="/settings"
              icon="i-lucide-settings"
              color="neutral"
              variant="ghost"
              class="platform-icon-button"
              :aria-label="t('nav.settings')"
            />
          </UTooltip>
          <UTooltip :text="t('shell.signOut')">
            <UButton
              icon="i-lucide-log-out"
              color="neutral"
              variant="ghost"
              class="platform-sign-out"
              :aria-label="t('shell.signOut')"
              :loading="signingOut"
              :disabled="signingOut"
              @click="signOut"
            >
              <span v-if="!sidebarCollapsed">{{ t('shell.signOut') }}</span>
            </UButton>
          </UTooltip>
        </div>
        <div class="platform-powered-by">
          <UTooltip :text="`${t('shell.poweredBy')} HR365° · datlabs.in`">
            <a
              href="https://datlabs.in"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="HR365° by Datlabs (datlabs.in)"
              class="inline-flex items-center gap-1.5"
            >
              <span v-if="!sidebarCollapsed">{{ t('shell.poweredBy') }}</span>
              <BrandMark />
              <span
                v-if="!sidebarCollapsed"
                class="hr365-wordmark text-[11px]"
              >
                <span class="hr365-wordmark-hr">HR</span><span class="hr365-wordmark-num">365</span><span class="hr365-wordmark-deg">°</span>
              </span>
              <span v-if="!sidebarCollapsed">·</span>
              <span
                v-if="!sidebarCollapsed"
                class="font-medium text-primary"
              >datlabs.in</span>
            </a>
          </UTooltip>
        </div>
      </div>
    </aside>
    <div class="platform-body">
      <header class="platform-header">
        <UTooltip :text="sidebarCollapsed ? t('shell.expandSidebar') : t('shell.collapseSidebar')">
          <UButton
            :icon="sidebarCollapsed ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'"
            color="neutral"
            variant="ghost"
            class="platform-icon-button platform-sidebar-toggle"
            :aria-label="sidebarCollapsed ? t('shell.expandSidebar') : t('shell.collapseSidebar')"
            :aria-expanded="!sidebarCollapsed"
            aria-controls="platform-primary-nav"
            @click="sidebarCollapsed = !sidebarCollapsed"
          />
        </UTooltip>

        <NuxtLink
          :to="workspace.link('/')"
          class="platform-mobile-brand"
          :aria-label="organizationName || 'Company workspace'"
        >
          <span class="platform-company-badge">
            <img
              v-if="organizationLogo && !companyLogoBroken"
              :src="organizationLogo"
              :alt="organizationName || 'Company logo'"
              class="platform-company-logo"
              @error="companyLogoBroken = true"
            >
            <span
              v-else-if="companyInitials"
              class="text-[11px] font-bold"
            >{{ companyInitials }}</span>
            <UIcon
              v-else
              name="i-lucide-building-2"
              class="size-4"
            />
          </span>
        </NuxtLink>
        <div class="platform-header-actions">
          <UTooltip :text="`${t('shell.searchPages')} (Ctrl+K)`">
            <UButton
              icon="i-lucide-search"
              color="neutral"
              variant="ghost"
              class="platform-search-trigger"
              :aria-label="t('shell.searchPages')"
              @click="openGlobalSearch"
            >
              <span class="platform-search-label">{{ t('shell.searchPages') }}</span><kbd class="platform-search-shortcut">⌘ / Ctrl K</kbd>
            </UButton>
          </UTooltip>
          <UDropdownMenu
            :items="languageMenuItems"
            :content="{ align: 'end' }"
          >
            <UTooltip :text="t('shell.switchLanguage')">
              <UButton
                icon="i-lucide-languages"
                color="neutral"
                variant="ghost"
                class="platform-icon-button"
                :aria-label="t('shell.switchLanguage')"
              />
            </UTooltip>
          </UDropdownMenu>
          <UTooltip :text="t('nav.help')">
            <UButton
              icon="i-lucide-circle-help"
              color="neutral"
              variant="ghost"
              to="/help"
              class="platform-icon-button"
              :aria-label="t('nav.help')"
              :aria-current="route.path === '/help' ? 'page' : undefined"
            />
          </UTooltip>
          <UTooltip :text="t('nav.notifications')">
            <UButton
              icon="i-lucide-bell"
              color="neutral"
              variant="ghost"
              to="/notifications"
              class="platform-icon-button"
              :aria-label="t('nav.notifications')"
              :aria-current="route.path === '/notifications' ? 'page' : undefined"
            />
          </UTooltip>
          <ClientOnly>
            <UTooltip :text="t('shell.toggleColorMode')">
              <UColorModeButton class="platform-icon-button" />
            </UTooltip>
            <template #fallback>
              <span
                class="platform-icon-button"
                aria-hidden="true"
              />
            </template>
          </ClientOnly>
          <NuxtLink
            to="/profile"
            class="platform-profile platform-header-profile"
            :aria-label="t('shell.profileAria', { name: auth.displayName.value })"
            :title="auth.displayName.value"
          >
            <EmployeeAvatar
              :src="auth.user.value?.photo_url"
              :name="auth.displayName.value"
              size="md"
            />
            <span class="platform-profile-copy">
              <span class="platform-profile-name">{{ auth.displayName.value }}</span>
            </span>
          </NuxtLink>
        </div>
      </header>
      <main
        id="platform-content"
        class="platform-content"
        tabindex="-1"
      >
        <slot />
      </main>
    </div>
    <UModal
      v-model:open="globalSearchOpen"
      :title="t('shell.searchTitle')"
      :description="t('shell.searchDescription')"
    >
      <template #body>
        <section class="platform-search">
          <UInput
            v-model="globalSearchQuery"
            icon="i-lucide-search"
            :placeholder="t('shell.searchPages')"
            autocomplete="off"
            autofocus
            size="lg"
            class="w-full"
            @keydown.enter="globalSearchResults[0] && visitSearchResult(globalSearchResults[0])"
          />
          <p class="mt-3 text-xs text-muted">
            {{ t('shell.searchingWorkspace', { workspace: workspaceLabel(currentWorkspace) }) }}
          </p>
          <div
            v-if="globalSearchResults.length"
            class="mt-4 grid max-h-80 gap-1 overflow-y-auto"
          >
            <button
              v-for="item in globalSearchResults"
              :key="item.to"
              type="button"
              class="flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-left text-sm font-medium transition-colors hover:bg-muted/10 focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-primary"
              @click="visitSearchResult(item)"
            >
              <UIcon
                :name="item.icon"
                class="size-5 shrink-0 text-muted"
              />
              <span class="min-w-0 flex-1 truncate">{{ item.label }}</span>
              <UIcon
                name="i-lucide-arrow-right"
                class="size-4 text-muted"
              />
            </button>
          </div>
          <div
            v-else
            class="mt-4 rounded-xl border border-dashed border-[var(--people-border)] px-4 py-8 text-center"
            role="status"
          >
            <p class="font-semibold">
              {{ t('shell.noMatchingPages') }}
            </p>
            <p class="mt-1 text-sm text-muted">
              {{ t('shell.tryAnotherPage') }}
            </p>
          </div>
        </section>
      </template>
    </UModal>
    <nav
      class="platform-mobile-nav"
      aria-label="Mobile navigation"
    >
      <div class="mx-auto flex max-w-lg items-center justify-around gap-1">
        <UButton
          :to="workspace.link('/')"
          icon="i-lucide-house"
          variant="ghost"
          color="neutral"
          class="min-h-12 flex-1 flex-col text-xs"
          :aria-label="t('shell.home')"
          :aria-current="route.path === '/' ? 'page' : undefined"
        >
          {{ t('shell.home') }}
        </UButton>
        <UButton
          v-if="availableWorkspaces.length > 1"
          icon="i-lucide-layout-grid"
          variant="ghost"
          color="neutral"
          class="min-h-12 flex-1 flex-col text-xs"
          :aria-label="`${t('shell.workspace')}: ${workspaceLabel(currentWorkspace)}`"
          aria-haspopup="dialog"
          :aria-expanded="mobileOpen && mobileGroup === 'Workspace'"
          :data-selected="mobileOpen && mobileGroup === 'Workspace'"
          @click="openMobileGroup('Workspace')"
        >
          {{ t('shell.workspace') }}
        </UButton>
        <UButton
          v-for="item in mobileTabs"
          :key="item.to"
          :to="workspace.link(item.to)"
          :icon="item.icon"
          :aria-current="route.path === item.to || route.path.startsWith(`${item.to}/`) ? 'page' : undefined"
          variant="ghost"
          color="neutral"
          class="min-h-12 flex-1 flex-col text-xs leading-tight"
        >
          {{ item.label }}
        </UButton>
        <UButton
          icon="i-lucide-menu"
          color="neutral"
          variant="ghost"
          size="sm"
          class="min-h-12 min-w-0 flex-1 flex-col gap-0.5 px-1 py-2 text-xs"
          :aria-label="t('shell.more')"
          aria-haspopup="dialog"
          :aria-expanded="mobileOpen && mobileGroup === 'More'"
          :data-selected="(mobileOpen && mobileGroup === 'More') || mobileSheetItems.some(item => route.path === item.to || route.path.startsWith(`${item.to}/`))"
          @click="openMobileGroup('More')"
        >
          {{ t('shell.more') }}
        </UButton>
      </div>
    </nav>
    <UDrawer
      v-model:open="mobileOpen"
      :title="mobileGroup === 'Workspace' ? t('shell.workspace') : t('shell.more')"
      :description="workspaceLabel(currentWorkspace)"
      direction="bottom"
      close
      :ui="{ content: 'max-h-[80dvh]', container: 'min-h-0', body: 'overflow-y-auto', footer: 'shrink-0 border-t border-[var(--people-border)] pb-[max(16px,env(safe-area-inset-bottom))]' }"
    >
      <template #body>
        <div
          v-if="mobileGroup === 'Workspace'"
          class="space-y-3"
        >
          <UButton
            v-for="item in availableWorkspaces"
            :key="item"
            :icon="WORKSPACES.find(definition => definition.key === item)?.icon"
            :variant="item === currentWorkspace ? 'soft' : 'ghost'"
            color="neutral"
            block
            class="min-h-12 justify-start"
            :aria-pressed="item === currentWorkspace"
            @click="workspace.select(item, '/'); mobileOpen = false"
          >
            {{ workspaceLabel(item) }}
            <UIcon
              v-if="item === currentWorkspace"
              name="i-lucide-check"
            />
          </UButton>
        </div>
        <div
          v-else
          class="platform-mobile-links"
        >
          <NuxtLink
            v-for="item in mobileSheetItems"
            :key="item.to"
            :to="workspace.link(item.to)"
            class="platform-nav-link"
            :aria-current="route.path === item.to ? 'page' : undefined"
            @click="mobileOpen = false"
          >
            <UIcon
              :name="item.icon"
              class="size-5 shrink-0"
            />
            {{ item.label }}
          </NuxtLink>
        </div>
        <p
          v-if="mobileGroup !== 'Workspace' && !mobileSheetItems.length"
          class="py-6 text-sm text-muted"
        >
          {{ t('shell.noPagesAvailable') }}
        </p>
      </template>
      <template
        v-if="mobileGroup === 'More'"
        #footer
      >
        <UButton
          class="platform-mobile-sign-out text-[var(--people-forest-ink)] bg-[var(--people-forest)] hover:bg-[var(--people-surface)]"
          icon="i-lucide-log-out"
          color="neutral"
          variant="soft"
          :loading="signingOut"
          :disabled="signingOut"
          @click="signOut"
        >
          {{ t('shell.signOut') }}
        </UButton>
      </template>
    </UDrawer>
  </div>
</template>
