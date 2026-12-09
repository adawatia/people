<script setup lang="ts">
import { WORKSPACES, type Workspace } from '~/composables/useWorkspace'

export interface MobileNavItem {
  label: string
  icon: string
  to: string
}

const open = defineModel<boolean>('open', { default: false })

const props = defineProps<{
  mobileGroup: string
  currentWorkspace: Workspace
  availableWorkspaces: Workspace[]
  mobileTabs: MobileNavItem[]
  mobileSheetItems: MobileNavItem[]
  signingOut: boolean
  workspaceLabel: (key: Workspace) => string
}>()

const emit = defineEmits<{
  openGroup: [label: string]
  signOut: []
  heightChange: [height: number]
}>()

const route = useRoute()
const workspace = useWorkspace()
const { t } = useI18n()
const navRoot = useTemplateRef<HTMLElement>('navRoot')
const keyboardOpen = ref(false)
let navObserver: ResizeObserver | undefined
let baselineHeight = 0
let lastWidth = 0

function updateKeyboardState() {
  if (!import.meta.client) return
  const vv = window.visualViewport
  if (!vv) return
  if (Math.abs(window.innerWidth - lastWidth) > 40) {
    lastWidth = window.innerWidth
    baselineHeight = vv.height
  } else if (vv.height > baselineHeight) {
    baselineHeight = vv.height
  }
  const refHeight = Math.max(baselineHeight, window.innerHeight)
  const activeTag = document.activeElement?.tagName
  const inputFocused = activeTag === 'INPUT' || activeTag === 'TEXTAREA' || activeTag === 'SELECT'
  const isOpen = inputFocused && refHeight > 0 && vv.height < refHeight * 0.78
  if (keyboardOpen.value !== isOpen) {
    keyboardOpen.value = isOpen
    if (isOpen) emit('heightChange', 0)
    else if (navRoot.value) emit('heightChange', Math.ceil(navRoot.value.getBoundingClientRect().height))
  }
}

onMounted(() => {
  const nav = navRoot.value
  if (nav) {
    const reportHeight = () => {
      if (!keyboardOpen.value) emit('heightChange', Math.ceil(nav.getBoundingClientRect().height))
    }
    reportHeight()
    navObserver = new ResizeObserver(reportHeight)
    navObserver.observe(nav)
  }
  lastWidth = window.innerWidth
  baselineHeight = window.visualViewport?.height || window.innerHeight
  window.visualViewport?.addEventListener('resize', updateKeyboardState)
})

onBeforeUnmount(() => {
  navObserver?.disconnect()
  window.visualViewport?.removeEventListener('resize', updateKeyboardState)
})
</script>

<template>
  <nav
    v-show="!keyboardOpen"
    ref="navRoot"
    class="platform-mobile-nav"
    aria-label="Mobile navigation"
  >
    <div class="platform-mobile-tab-list">
      <UButton
        :to="workspace.link('/')"
        icon="i-lucide-house"
        variant="ghost"
        color="neutral"
        class="min-h-12 min-w-0 flex-1 flex-col gap-0.5 rounded-lg px-1.5 py-1.5 text-[11px] leading-tight"
        :aria-label="t('shell.home')"
        :aria-current="route.path === '/' ? 'page' : undefined"
      >
        <span class="truncate">{{ t('shell.home') }}</span>
      </UButton>
      <UButton
        v-for="item in props.mobileTabs"
        :key="item.to"
        :to="workspace.link(item.to)"
        :icon="item.icon"
        :aria-current="route.path === item.to || route.path.startsWith(`${item.to}/`) ? 'page' : undefined"
        variant="ghost"
        color="neutral"
        class="min-h-12 min-w-0 flex-1 flex-col gap-0.5 rounded-lg px-1.5 py-1.5 text-[11px] leading-tight"
      >
        <span class="truncate">{{ item.label }}</span>
      </UButton>
      <UButton
        icon="i-lucide-menu"
        color="neutral"
        variant="ghost"
        size="sm"
        class="min-h-12 min-w-0 flex-1 flex-col gap-0.5 rounded-lg px-1.5 py-1.5 text-[11px] leading-tight"
        :aria-label="t('shell.more')"
        aria-haspopup="dialog"
        :aria-expanded="open && props.mobileGroup === 'More'"
        :data-selected="(open && props.mobileGroup === 'More') || props.mobileSheetItems.some(item => route.path === item.to || route.path.startsWith(`${item.to}/`))"
        @click="emit('openGroup', 'More')"
      >
        <span class="truncate">{{ t('shell.more') }}</span>
      </UButton>
    </div>
  </nav>
  <UDrawer
    v-model:open="open"
    :title="props.mobileGroup === 'Workspace' ? t('shell.workspace') : t('shell.more')"
    :description="props.workspaceLabel(props.currentWorkspace)"
    direction="bottom"
    close
    :ui="{ content: 'max-h-[88dvh]', container: 'min-h-0', body: 'min-h-0 overflow-y-auto overscroll-contain', footer: 'shrink-0 gap-2.5 border-t border-[var(--people-border)] px-4 pt-3.5 pb-[max(16px,env(safe-area-inset-bottom))]' }"
  >
    <template #body>
      <div
        v-if="props.mobileGroup === 'Workspace'"
        class="space-y-3"
      >
        <UButton
          v-for="item in props.availableWorkspaces"
          :key="item"
          :icon="WORKSPACES.find(definition => definition.key === item)?.icon"
          :variant="item === props.currentWorkspace ? 'soft' : 'ghost'"
          color="neutral"
          block
          class="min-h-12 justify-start"
          :aria-pressed="item === props.currentWorkspace"
          @click="workspace.select(item, '/'); open = false"
        >
          {{ props.workspaceLabel(item) }}
          <UIcon
            v-if="item === props.currentWorkspace"
            name="i-lucide-check"
          />
        </UButton>
      </div>
      <div
        v-else
        class="platform-mobile-links"
      >
        <NuxtLink
          v-for="item in props.mobileSheetItems"
          :key="item.to"
          :to="workspace.link(item.to)"
          class="platform-nav-link"
          :aria-current="route.path === item.to || (item.to !== '/' && route.path.startsWith(`${item.to}/`)) ? 'page' : undefined"
          @click="open = false"
        >
          <UIcon
            :name="item.icon"
            class="size-5 shrink-0"
          />
          {{ item.label }}
        </NuxtLink>
      </div>
      <slot
        v-if="props.mobileGroup === 'More'"
        name="install"
      />
      <p
        v-if="props.mobileGroup !== 'Workspace' && !props.mobileSheetItems.length"
        class="py-6 text-sm text-muted"
      >
        {{ t('shell.noPagesAvailable') }}
      </p>
    </template>
    <template
      v-if="props.mobileGroup === 'More'"
      #footer
    >
      <slot name="preferences" />
      <UButton
        class="platform-mobile-sign-out text-[var(--people-forest-ink)] bg-[var(--people-forest)] hover:bg-[var(--people-surface)]"
        icon="i-lucide-log-out"
        color="neutral"
        variant="soft"
        :loading="props.signingOut"
        :disabled="props.signingOut"
        @click="emit('signOut')"
      >
        {{ t('shell.signOut') }}
      </UButton>
    </template>
  </UDrawer>
</template>
