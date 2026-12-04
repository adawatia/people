import type { HrmsNotification } from '#shared/types/notification'
import type { PaginatedResponse } from '#shared/types/pagination'

const DESKTOP_ALERTS_KEY = 'hr365_desktop_notifications_enabled'
const POLL_INTERVAL_MS = 60_000

function safeNotificationTarget(link?: string | null) {
  return safeInternalPath(link, '/notifications')
}

export function useNotificationCenter() {
  const api = useHrmsApi()
  const auth = useAuth()
  const workspace = useWorkspace()
  const router = useRouter()
  const toast = useToast()
  const nuxtApp = useNuxtApp()
  const { t } = useI18n()

  const unreadCount = useState<number>('notification_center_unread', () => 0)
  const recentItems = useState<HrmsNotification[]>('notification_center_recent', () => [])
  const loadingRecent = useState<boolean>('notification_center_loading', () => false)
  const recentError = useState<boolean>('notification_center_error', () => false)
  const desktopAlertsEnabled = useState<boolean>('notification_center_desktop_enabled', () => false)
  const browserPermission = useState<NotificationPermission | 'unsupported'>('notification_center_permission', () => 'default')
  const initialized = useState<boolean>('notification_center_initialized', () => false)
  const markingIds = reactive(new Set<number>())
  let lastAlertId: number | undefined
  let polling = false

  function isCurrentAccount(id: number) {
    return auth.user.value?.id === id && !auth.user.value.is_superuser
  }

  watch(() => auth.user.value?.id, () => {
    unreadCount.value = 0
    recentItems.value = []
    loadingRecent.value = false
    recentError.value = false
    lastAlertId = undefined
    nuxtApp.runWithContext(() => clearNuxtData(['notifications', 'notification-count']))
  }, { flush: 'sync' })

  function syncPermissionState() {
    if (!import.meta.client) return
    if (!('Notification' in window)) {
      browserPermission.value = 'unsupported'
      desktopAlertsEnabled.value = false
      return
    }
    browserPermission.value = Notification.permission
    try {
      const saved = localStorage.getItem(DESKTOP_ALERTS_KEY)
      desktopAlertsEnabled.value = saved === 'true' && Notification.permission === 'granted'
    } catch {
      desktopAlertsEnabled.value = false
    }
  }

  async function fetchRecent() {
    const id = auth.user.value?.id
    if (id === undefined || !isCurrentAccount(id) || loadingRecent.value) return
    loadingRecent.value = true
    try {
      const res = await api.request<PaginatedResponse<HrmsNotification>>('notifications', {
        query: { page: 1, page_size: 5 }
      })
      if (!isCurrentAccount(id)) return
      recentItems.value = res.items
      recentError.value = false
    } catch {
      if (isCurrentAccount(id)) recentError.value = true
    } finally {
      if (isCurrentAccount(id)) loadingRecent.value = false
    }
  }

  function emitPopups(newest: HrmsNotification) {
    const target = workspace.link(safeNotificationTarget(newest.link))
    toast.add({
      title: newest.title,
      description: newest.message,
      icon: 'i-lucide-bell-ring',
      color: 'primary',
      actions: [{
        label: t('notificationsCenter.view'),
        color: 'primary',
        variant: 'soft',
        onClick: () => {
          void router.push(target)
        }
      }]
    })

    if (import.meta.client && desktopAlertsEnabled.value && browserPermission.value === 'granted' && 'Notification' in window) {
      try {
        const native = new Notification(newest.title, {
          body: newest.message,
          icon: '/icon-192.png',
          tag: `hr365-notif-${newest.notification_id}`
        })
        native.onclick = () => {
          window.focus()
          void router.push(target)
          native.close()
        }
      } catch {
        // Ignore browser notification errors in restricted contexts
      }
    }
  }

  async function pollUnreadCount() {
    const id = auth.user.value?.id
    if (id === undefined || !isCurrentAccount(id) || polling || document.visibilityState !== 'visible') return
    polling = true
    try {
      const res = await api.request<{ unread_count: number }>('notifications/unread-count')
      if (!isCurrentAccount(id)) return
      const previousCount = unreadCount.value
      unreadCount.value = res.unread_count
      if (!res.unread_count) {
        lastAlertId ??= 0
      } else if (lastAlertId === undefined || res.unread_count > previousCount) {
        const result = await api.request<PaginatedResponse<HrmsNotification>>('notifications', {
          query: { page: 1, page_size: 1, unread: true }
        })
        const newest = result.items[0]
        if (!isCurrentAccount(id) || !newest) return
        if (lastAlertId !== undefined && newest.notification_id > lastAlertId) emitPopups(newest)
        lastAlertId = Math.max(lastAlertId ?? 0, newest.notification_id)
      }
    } catch {
      // Retry on the next poll.
    } finally {
      polling = false
    }
  }

  async function markRead(item: HrmsNotification) {
    const id = auth.user.value?.id
    if (id === undefined || !isCurrentAccount(id) || item.is_read || markingIds.has(item.notification_id)) return
    markingIds.add(item.notification_id)
    try {
      await api.request(`notifications/${item.notification_id}/read`, { method: 'PATCH' })
      if (!isCurrentAccount(id)) return
      recentItems.value = recentItems.value.map(entry =>
        entry.notification_id === item.notification_id ? { ...entry, is_read: true } : entry
      )
      unreadCount.value = Math.max(0, unreadCount.value - 1)
      await nuxtApp.runWithContext(() => refreshNuxtData(['notifications', 'notification-count']))
    } catch {
      if (isCurrentAccount(id)) toast.add({ title: t('notificationsCenter.markError'), color: 'error' })
    } finally {
      markingIds.delete(item.notification_id)
    }
  }

  async function openNotification(item: HrmsNotification) {
    await markRead(item)
    await router.push(workspace.link(safeNotificationTarget(item.link)))
  }

  async function toggleDesktopAlerts() {
    if (!import.meta.client || !('Notification' in window)) return
    if (desktopAlertsEnabled.value) {
      desktopAlertsEnabled.value = false
      try {
        localStorage.setItem(DESKTOP_ALERTS_KEY, 'false')
      } catch {
        // Ignore storage errors
      }
      return
    }
    let permission = Notification.permission
    if (permission === 'default') {
      permission = await Notification.requestPermission()
    }
    browserPermission.value = permission
    if (permission === 'granted') {
      desktopAlertsEnabled.value = true
      try {
        localStorage.setItem(DESKTOP_ALERTS_KEY, 'true')
      } catch {
        // Ignore storage errors
      }
      toast.add({
        title: t('notificationsCenter.desktopEnabledTitle'),
        description: t('notificationsCenter.desktopEnabledDesc'),
        icon: 'i-lucide-bell-check',
        color: 'success'
      })
    } else if (permission === 'denied') {
      desktopAlertsEnabled.value = false
      toast.add({
        title: t('notificationsCenter.desktopBlockedTitle'),
        description: t('notificationsCenter.desktopBlockedDesc'),
        icon: 'i-lucide-bell-off',
        color: 'warning'
      })
    }
  }

  function startPolling() {
    if (!import.meta.client || initialized.value || auth.user.value?.is_superuser) return
    initialized.value = true
    syncPermissionState()
    void pollUnreadCount()

    const onVisibility = () => {
      if (document.visibilityState === 'visible') void pollUnreadCount()
    }
    document.addEventListener('visibilitychange', onVisibility)
    const timer = setInterval(() => {
      void pollUnreadCount()
    }, POLL_INTERVAL_MS)

    onBeforeUnmount(() => {
      document.removeEventListener('visibilitychange', onVisibility)
      if (timer) clearInterval(timer)
      initialized.value = false
    })
  }

  return {
    unreadCount,
    recentItems,
    loadingRecent,
    recentError,
    desktopAlertsEnabled,
    browserPermission,
    fetchRecent,
    pollUnreadCount,
    markRead,
    openNotification,
    toggleDesktopAlerts,
    startPolling
  }
}
