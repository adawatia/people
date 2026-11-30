import type { HrmsNotification } from '#shared/types/notification'
import type { PaginatedResponse } from '#shared/types/pagination'

const DESKTOP_ALERTS_KEY = 'hr365_desktop_notifications_enabled'
const POLL_INTERVAL_MS = 60_000

function safeNotificationTarget(link?: string | null) {
  if (link && link.startsWith('/') && !link.startsWith('//')) return link
  return '/notifications'
}

export function useNotificationCenter() {
  const api = useHrmsApi()
  const auth = useAuth()
  const workspace = useWorkspace()
  const router = useRouter()
  const toast = useToast()
  const { t } = useI18n()

  const unreadCount = useState<number>('notification_center_unread', () => 0)
  const recentItems = useState<HrmsNotification[]>('notification_center_recent', () => [])
  const loadingRecent = useState<boolean>('notification_center_loading', () => false)
  const desktopAlertsEnabled = useState<boolean>('notification_center_desktop_enabled', () => false)
  const browserPermission = useState<NotificationPermission | 'unsupported'>('notification_center_permission', () => 'default')
  const initialized = useState<boolean>('notification_center_initialized', () => false)
  const lastCount = useState<number | null>('notification_center_last_count', () => null)

  let timer: ReturnType<typeof setInterval> | undefined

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

  async function fetchRecent(unreadOnly = false) {
    if (!auth.user.value) return
    loadingRecent.value = true
    try {
      const res = await api.request<PaginatedResponse<HrmsNotification>>('notifications', {
        query: {
          page: 1,
          page_size: 5,
          ...(unreadOnly ? { unread: true } : {})
        }
      })
      recentItems.value = res.items || []
    } catch {
      // Keep existing recent items on transient error
    } finally {
      loadingRecent.value = false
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
    if (!auth.user.value) return
    if (import.meta.client && document.visibilityState !== 'visible') return
    try {
      const res = await api.request<{ unread_count: number }>('notifications/unread-count')
      const next = res.unread_count ?? 0
      const prev = lastCount.value
      unreadCount.value = next
      lastCount.value = next
      if (prev !== null && next > prev) {
        await fetchRecent(true)
        const newest = recentItems.value[0]
        if (newest) emitPopups(newest)
      }
    } catch {
      // Ignore transient polling failures
    }
  }

  async function markRead(item: HrmsNotification) {
    if (item.is_read) return
    try {
      await api.request(`notifications/${item.notification_id}/read`, { method: 'POST' })
      recentItems.value = recentItems.value.map(entry =>
        entry.notification_id === item.notification_id ? { ...entry, is_read: true } : entry
      )
      unreadCount.value = Math.max(0, unreadCount.value - 1)
      lastCount.value = unreadCount.value
    } catch {
      // Ignore transient mark-read failures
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
    if (!import.meta.client || initialized.value) return
    initialized.value = true
    syncPermissionState()
    void pollUnreadCount()

    const onVisibility = () => {
      if (document.visibilityState === 'visible') void pollUnreadCount()
    }
    document.addEventListener('visibilitychange', onVisibility)
    timer = setInterval(() => {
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
