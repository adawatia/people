<script setup lang="ts">
const { t } = useI18n()
const route = useRoute()
const workspace = useWorkspace()
const {
  unreadCount,
  recentItems,
  loadingRecent,
  recentError,
  desktopAlertsEnabled,
  browserPermission,
  fetchRecent,
  openNotification,
  toggleDesktopAlerts,
  startPolling
} = useNotificationCenter()

const open = ref(false)
const badgeLabel = computed(() => unreadCount.value > 99 ? '99+' : String(unreadCount.value))

onMounted(() => {
  startPolling()
})

watch(open, (isOpen) => {
  if (isOpen) void fetchRecent()
})
</script>

<template>
  <ClientOnly>
    <UPopover
      v-model:open="open"
      :content="{ align: 'end', sideOffset: 8 }"
    >
      <UTooltip :text="t('nav.notifications')">
        <UButton
          icon="i-lucide-bell"
          color="neutral"
          variant="ghost"
          class="platform-icon-button relative"
          :aria-label="unreadCount ? `${t('nav.notifications')} (${unreadCount})` : t('nav.notifications')"
          :aria-current="route.path === '/notifications' ? 'page' : undefined"
        >
          <span
            v-if="unreadCount > 0"
            class="absolute top-1.5 right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold leading-none text-white tabular-nums"
          >
            {{ badgeLabel }}
          </span>
        </UButton>
      </UTooltip>

      <template #content>
        <div class="w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] shadow-xl">
          <div class="flex items-center justify-between border-b border-[var(--people-border)] px-4 py-3">
            <div class="flex items-center gap-2">
              <p class="text-sm font-semibold">
                {{ t('nav.notifications') }}
              </p>
              <UBadge
                v-if="unreadCount > 0"
                color="primary"
                variant="soft"
                size="xs"
              >
                {{ unreadCount }}
              </UBadge>
            </div>
            <UButton
              v-if="browserPermission !== 'unsupported'"
              size="xs"
              :color="desktopAlertsEnabled ? 'primary' : 'neutral'"
              :variant="desktopAlertsEnabled ? 'soft' : 'ghost'"
              :icon="desktopAlertsEnabled ? 'i-lucide-bell-ring' : 'i-lucide-bell-plus'"
              @click="toggleDesktopAlerts"
            >
              {{ desktopAlertsEnabled ? t('notificationsCenter.desktopOn') : t('notificationsCenter.enableDesktop') }}
            </UButton>
          </div>

          <ListSkeleton
            v-if="loadingRecent && !recentItems.length"
            variant="rows"
            :count="3"
          />

          <div
            v-if="recentError && !loadingRecent"
            class="px-4 py-4"
            role="alert"
          >
            <p class="text-sm font-medium">
              {{ t(recentItems.length ? 'notificationsCenter.refreshError' : 'notificationsCenter.loadError') }}
            </p>
            <UButton
              class="mt-2"
              size="xs"
              variant="outline"
              @click="fetchRecent()"
            >
              {{ t('notificationsCenter.retry') }}
            </UButton>
          </div>

          <div
            v-if="recentItems.length"
            class="max-h-80 divide-y divide-[var(--people-border)] overflow-y-auto"
          >
            <button
              v-for="item in recentItems"
              :key="item.notification_id"
              type="button"
              class="flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-muted/5"
              :class="{ 'bg-primary/5': !item.is_read }"
              @click="open = false; openNotification(item)"
            >
              <span
                class="mt-1.5 size-2 shrink-0 rounded-full"
                :class="item.is_read ? 'bg-transparent' : 'bg-primary'"
              />
              <div class="min-w-0 flex-1">
                <p class="truncate text-sm font-medium">
                  {{ item.title }}
                </p>
                <p class="mt-0.5 line-clamp-2 text-xs text-muted">
                  {{ item.message }}
                </p>
              </div>
            </button>
          </div>

          <div
            v-else-if="!loadingRecent && !recentError"
            class="px-4 py-8 text-center"
          >
            <UIcon
              name="i-lucide-bell-off"
              class="mx-auto size-6 text-muted"
            />
            <p class="mt-2 text-sm font-medium">
              {{ t('notificationsCenter.emptyTitle') }}
            </p>
            <p class="mt-1 text-xs text-muted">
              {{ t('notificationsCenter.emptyDesc') }}
            </p>
          </div>

          <div class="border-t border-[var(--people-border)] px-4 py-2.5">
            <UButton
              :to="workspace.link('/notifications')"
              variant="ghost"
              color="neutral"
              size="sm"
              block
              trailing-icon="i-lucide-arrow-right"
              @click="open = false"
            >
              {{ t('notificationsCenter.viewAll') }}
            </UButton>
          </div>
        </div>
      </template>
    </UPopover>

    <template #fallback>
      <UButton
        icon="i-lucide-bell"
        color="neutral"
        variant="ghost"
        :to="workspace.link('/notifications')"
        class="platform-icon-button"
        :aria-label="t('nav.notifications')"
      />
    </template>
  </ClientOnly>
</template>
