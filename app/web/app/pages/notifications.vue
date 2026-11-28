<script setup lang="ts">
import type { PaginatedResponse } from '#shared/types/pagination'

import type { HrmsNotification } from '#shared/types/notification'

const { t, locale } = useI18n()
useSeoMeta({ title: () => t('nav.notifications') })
const api = useHrmsApi()
const toast = useToast()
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
const iconFor = (type: string) => type.includes('leave') ? 'i-lucide-calendar-days' : type.includes('attendance') ? 'i-lucide-calendar-check-2' : type.includes('overtime') ? 'i-lucide-timer' : 'i-lucide-bell'
const timeAgo = (value: string) => new Intl.RelativeTimeFormat(locale.value === 'hi' ? 'hi' : 'en', { numeric: 'auto' }).format(-Math.max(1, Math.round((Date.now() - new Date(value).getTime()) / 3600000)), 'hour')
async function markRead(item: HrmsNotification) {
  if (item.is_read || markingAll.value || workingId.value !== null) return
  workingId.value = item.notification_id
  try {
    await api.request(`notifications/${item.notification_id}/read`, { method: 'PATCH' })
    await Promise.all([refresh(), refreshCounts()])
  } catch {
    toast.add({ title: t('notifications.updateError'), description: t('common.tryAgainMoment'), color: 'error' })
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
    toast.add({ title: t('notifications.updateError'), description: t('common.tryAgainMoment'), color: 'error' })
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
    toast.add({ title: t('notifications.allCaughtUp'), color: 'success', icon: 'i-lucide-check-check' })
  } catch {
    toast.add({ title: t('notifications.markAllError'), description: t('common.tryAgainMoment'), color: 'error' })
  } finally {
    markingAll.value = false
  }
}
</script>

<template>
  <div class="people-page mx-auto max-w-4xl">
    <DataFeedback
      :pending="pending"
      :error="error"
      :has-data="Boolean(notifications)"
    />
    <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 class="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ t('nav.notifications') }}
        </h1><p class="mt-2 text-sm text-muted">
          {{ t('notifications.subtitle') }}
        </p>
      </div><UButton
        v-if="unread"
        color="neutral"
        variant="soft"
        icon="i-lucide-check-check"
        :loading="markingAll"
        :disabled="markingAll || workingId !== null"
        @click="markAll"
      >
        {{ t('notifications.markAllRead') }}
      </UButton>
    </div>
    <ListControls
      v-model:search="list.search.value"
      :active="list.active.value"
      :search-placeholder="t('notifications.searchPlaceholder')"
      @clear="list.clear"
    >
      <template #quick>
        <UButton
          v-for="option in [{ key: 'all', label: t('notifications.all') }, { key: 'unread', label: t('notifications.unreadCount', { count: unread }) }]"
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
    <UAlert
      v-if="error"
      class="mt-5"
      color="warning"
      variant="soft"
      icon="i-lucide-bell-off"
      :title="t('notifications.loadErrorTitle')"
      :description="t('notifications.loadErrorDescription')"
      :actions="[{ label: t('notifications.refresh'), onClick: () => refresh() }]"
    />
    <section
      v-else
      class="people-card mt-5 overflow-hidden"
    >
      <div
        v-if="pending && !notifications"
        class="space-y-3 p-5"
      >
        <USkeleton
          v-for="i in 5"
          :key="i"
          class="h-20 w-full"
        />
      </div>
      <ListEmptyState
        v-else-if="!error && !visible.length"
        :title="list.active.value ? t('notifications.noMatching') : t('notifications.allCaughtUp')"
        :description="t('notifications.emptyDescription')"
        :filtered="list.active.value"
        icon="i-lucide-bell"
        @reset="list.clear"
      />
      <div
        v-else-if="visible.length"
        class="divide-y divide-[var(--people-border)]"
      >
        <div
          v-for="item in visible"
          :key="item.notification_id"
          class="flex items-start gap-3 p-4 transition-colors hover:bg-muted/5 sm:px-6"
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
              <span class="flex items-start justify-between gap-3">
                <span class="font-semibold">{{ item.title }}</span>
                <span class="shrink-0 text-xs text-muted">{{ timeAgo(item.created_at) }}</span>
              </span>
              <span class="mt-1 block text-sm leading-6 text-muted">{{ item.message }}</span>
            </span>
          </button>
          <div class="flex shrink-0 items-center gap-1.5">
            <UTooltip
              v-if="!item.is_read"
              :text="t('notifications.unread')"
            >
              <span class="size-2 rounded-full bg-primary" />
            </UTooltip>
            <UDropdownMenu
              :items="[[
                ...(!item.is_read ? [{ label: t('notifications.markAsRead'), icon: 'i-lucide-check', onSelect: () => markRead(item) }] : []),
                ...(item.link ? [{ label: t('notifications.openRelatedPage'), icon: 'i-lucide-arrow-right', onSelect: () => openNotification(item) }] : [])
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
        </div>
      </div>
    </section>
    <ListPagination
      v-if="notifications"
      v-model:page="list.page.value"
      v-model:page-size="list.pageSize.value"
      :total="notifications?.total || 0"
      :total-pages="notifications?.total_pages"
      :loading="pending"
    />
  </div>
</template>
