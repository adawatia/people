<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { HrmsNotification } from '#shared/types/notification'

useSeoMeta({ title: 'Notifications' })
const api = useHrmsApi()
const toast = useToast()
const { unreadCount } = useNotificationCenter()
const list = useListState({ filter: 'all' })
const filter = list.field('filter')
const markingAll = ref(false)
const workingId = ref<number | null>(null)
const { data: rawNotifications, pending, error, refresh } = await useAsyncData('notifications', (_app, { signal }) => api.request<PaginatedResponse<HrmsNotification>>('notifications', { signal, query: { ...list.query.value, unread: filter.value === 'unread' ? true : undefined } }), { watch: [list.query, filter] })
const notifications = useRetainedData(rawNotifications)
const { data: rawCounts, refresh: refreshCounts } = await useAsyncData('notification-count', () => api.request<{ unread_count: number }>('notifications/unread-count'))
const counts = useRetainedData(rawCounts)
const visible = computed(() => notifications.value?.items || [])
const unread = computed(() => counts.value?.unread_count || 0)
watch(rawCounts, (value) => {
  if (value) unreadCount.value = value.unread_count
}, { immediate: true })
const filtered = computed(() => Boolean(list.query.value.search))
const emptyTitle = computed(() => filtered.value
  ? 'No matching notifications'
  : filter.value === 'unread' ? 'No unread notifications' : 'No notifications yet')
const iconFor = (type: string) => type.includes('leave') ? 'i-lucide-calendar-days' : type.includes('attendance') ? 'i-lucide-calendar-check-2' : type.includes('overtime') ? 'i-lucide-timer' : 'i-lucide-bell'
const timeAgo = (value?: string | null) => {
  if (!value) return '—'
  const ts = new Date(value).getTime()
  if (!Number.isFinite(ts)) return '—'
  return new Intl.RelativeTimeFormat('en', { numeric: 'auto' }).format(-Math.max(1, Math.round((Date.now() - ts) / 3600000)), 'hour')
}
async function markRead(item: HrmsNotification) {
  if (item.is_read || markingAll.value || workingId.value !== null) return
  workingId.value = item.notification_id
  try {
    await api.request(`notifications/${item.notification_id}/read`, { method: 'PATCH' })
    await Promise.all([refresh(), refreshCounts()])
  } catch {
    toast.add({ title: 'Could not update notification', description: 'Please try again.', color: 'error' })
  } finally {
    workingId.value = null
  }
}
async function openNotification(item: HrmsNotification) {
  if (markingAll.value || workingId.value !== null) return
  workingId.value = item.notification_id
  try {
    if (!item.is_read) {
      await api.request(`notifications/${item.notification_id}/read`, { method: 'PATCH' })
      await Promise.all([refresh(), refreshCounts()])
    }
    // Notification links are application paths, never arbitrary external URLs.
    // The link is stored server-side but is still treated as untrusted input.
    const target = safeInternalPath(item.link, '')
    if (target) await navigateTo(target)
  } catch {
    toast.add({ title: 'Could not update notification', description: 'Please try again.', color: 'error' })
  } finally {
    workingId.value = null
  }
}
async function markAll() {
  if (markingAll.value || workingId.value !== null) return
  markingAll.value = true
  try {
    await api.request('notifications/mark-all-read', { method: 'POST' })
    await Promise.all([refresh(), refreshCounts()])
    toast.add({ title: 'All caught up', color: 'success', icon: 'i-lucide-check-check' })
  } catch {
    toast.add({ title: 'Could not mark notifications read', description: 'Please try again.', color: 'error' })
  } finally {
    markingAll.value = false
  }
}
</script>

<template>
  <div class="people-page mx-auto max-w-4xl">
    <DataFeedback
      :pending="pending"
      :error="undefined"
      :has-data="Boolean(notifications)"
    />
    <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          Notifications
        </h1><p class="mt-2 text-sm text-muted">
          Approvals, attendance alerts, and account updates in one place.
        </p>
      </div><UButton
        v-if="unread > 0 && notifications && !error"
        color="neutral"
        variant="soft"
        icon="i-lucide-check-check"
        :loading="markingAll"
        :disabled="markingAll || workingId !== null"
        @click="markAll"
      >
        Mark all read
      </UButton>
    </div>
    <ListControls
      v-model:search="list.search.value"
      :active="list.active.value"
      :active-count="list.activeCount.value"
      search-placeholder="Search notifications"
      @clear="list.clear"
    >
      <template #quick>
        <UButton
          v-for="option in [{ key: 'all', label: 'All' }, { key: 'unread', label: unread > 0 ? `Unread (${unread})` : 'Unread' }]"
          :key="option.key"
          size="sm"
          :variant="filter === option.key ? 'soft' : 'ghost'"
          :color="filter === option.key ? 'primary' : 'neutral'"
          :aria-pressed="filter === option.key"
          @click="filter = option.key as 'all' | 'unread'"
        >
          {{ option.label }}
        </UButton>
      </template>
    </ListControls>
    <section
      v-if="error"
      class="notification-error mt-5"
      role="alert"
      aria-live="assertive"
    >
      <UIcon
        name="i-lucide-bell-off"
        class="notification-error-icon"
        aria-hidden="true"
      />
      <div class="notification-error-copy">
        <h2>{{ notifications ? 'Couldn’t refresh notifications' : 'Couldn’t load notifications' }}</h2>
        <p>{{ notifications ? 'Your previously loaded notifications are shown below.' : 'Try again to load your notifications.' }}</p>
      </div>
      <UButton
        class="notification-retry"
        color="neutral"
        variant="outline"
        icon="i-lucide-refresh-cw"
        :loading="pending"
        :disabled="pending"
        @click="refresh()"
      >
        Retry
      </UButton>
    </section>
    <section
      v-if="pending || visible.length || (notifications && !error)"
      class="people-card workforce-panel mt-5 overflow-hidden"
    >
      <ListSkeleton
        v-if="pending && !visible.length"
        variant="rows"
        :count="5"
      />
      <ListEmptyState
        v-else-if="!error && !visible.length"
        :title="emptyTitle"
        :description="filtered ? 'Try a different search.' : filter === 'unread' ? 'You’re all caught up.' : 'New notifications will appear here.'"
        :filtered="list.active.value"
        icon="i-lucide-bell"
        @reset="list.clear"
      />
      <div
        v-else-if="visible.length"
        :class="{ 'people-refetching': pending }"
      >
        <div class="divide-y divide-[var(--people-border)] md:hidden">
          <div
            v-for="item in visible"
            :key="item.notification_id"
            class="flex items-start gap-3 p-4 transition-colors hover:bg-muted/5"
            :class="!item.is_read && 'bg-[var(--people-forest)]'"
          >
            <button
              type="button"
              class="flex min-w-0 flex-1 gap-4 text-left"
              :disabled="markingAll || workingId !== null"
              @click="openNotification(item)"
            >
              <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--people-forest)]"><UIcon
                :name="iconFor(item.notification_type)"
                class="size-5"
              /></span>
              <span class="min-w-0 flex-1">
                <span class="notification-heading">
                  <span class="font-semibold">{{ item.title }}</span>
                  <span class="shrink-0 text-xs text-muted">{{ timeAgo(item.created_at) }}</span>
                </span>
                <span class="mt-1 block text-sm leading-6 text-muted">{{ item.message }}</span>
              </span>
            </button>
            <div class="flex shrink-0 items-center gap-1.5">
              <UTooltip
                v-if="!item.is_read"
                text="Unread"
              >
                <span class="size-2 rounded-full bg-primary" />
              </UTooltip>
              <UDropdownMenu
                :items="[[
                  ...(!item.is_read ? [{ label: 'Mark as read', icon: 'i-lucide-check', onSelect: () => markRead(item) }] : []),
                  ...(item.link ? [{ label: 'Open related page', icon: 'i-lucide-arrow-right', onSelect: () => openNotification(item) }] : [])
                ]]"
                :content="{ align: 'end' }"
              >
                <UTooltip text="More options">
                  <UButton
                    icon="i-lucide-ellipsis-vertical"
                    color="neutral"
                    variant="ghost"
                    size="xs"
                    aria-label="More options"
                  />
                </UTooltip>
              </UDropdownMenu>
            </div>
          </div>
        </div>

        <div class="hidden overflow-x-auto md:block">
          <table class="people-table min-w-[740px]">
            <thead>
              <tr>
                <th>Notification</th>
                <th>Message</th>
                <th>Received</th>
                <th>Status</th>
                <th class="text-right">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in visible"
                :key="item.notification_id"
                :class="!item.is_read && 'bg-[var(--people-forest)]/45'"
              >
                <td>
                  <button
                    type="button"
                    class="flex items-center gap-2.5 text-left font-semibold hover:text-primary"
                    :disabled="markingAll || workingId !== null"
                    @click="openNotification(item)"
                  >
                    <UIcon
                      :name="iconFor(item.notification_type)"
                      class="size-4 shrink-0 text-primary"
                    />
                    <span>{{ item.title }}</span>
                  </button>
                </td>
                <td class="max-w-md truncate text-muted">
                  {{ item.message }}
                </td>
                <td class="whitespace-nowrap text-muted">
                  {{ timeAgo(item.created_at) }}
                </td>
                <td>
                  <UBadge
                    :color="item.is_read ? 'neutral' : 'primary'"
                    variant="soft"
                    size="sm"
                  >
                    {{ item.is_read ? 'Read' : 'Unread' }}
                  </UBadge>
                </td>
                <td class="text-right">
                  <UDropdownMenu
                    :items="[[
                      ...(!item.is_read ? [{ label: 'Mark as read', icon: 'i-lucide-check', onSelect: () => markRead(item) }] : []),
                      ...(item.link ? [{ label: 'Open related page', icon: 'i-lucide-arrow-right', onSelect: () => openNotification(item) }] : [])
                    ]]"
                    :content="{ align: 'end' }"
                  >
                    <UTooltip text="More options">
                      <UButton
                        icon="i-lucide-ellipsis-vertical"
                        color="neutral"
                        variant="ghost"
                        size="xs"
                        aria-label="More options"
                      />
                    </UTooltip>
                  </UDropdownMenu>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
    <ListPagination
      v-if="notifications?.total"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="notifications?.total || 0"
      :total-pages="notifications?.total_pages"
      :loading="pending"
    />
  </div>
</template>
