interface InstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export default defineNuxtPlugin(() => {
  const display = window.matchMedia('(display-mode: standalone), (display-mode: minimal-ui), (display-mode: fullscreen)')
  const installed = ref(display.matches || Boolean((navigator as Navigator & { standalone?: boolean }).standalone))
  const installEvent = shallowRef<InstallPromptEvent>()
  const waiting = shallowRef<ServiceWorker>()
  const dismissedWorker = shallowRef<ServiceWorker>()
  const installing = ref(false)
  const updating = ref(false)
  const updateFailed = ref(false)
  const ready = ref(false)
  const ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  const android = /Android/.test(navigator.userAgent)
  let registration: ServiceWorkerRegistration | undefined
  let requestedWorker: ServiceWorker | undefined
  let updateTimeout: ReturnType<typeof setTimeout> | undefined

  async function install() {
    const event = installEvent.value
    if (!event || installing.value || installed.value) return false
    installEvent.value = undefined
    installing.value = true
    try {
      await event.prompt()
      const choice = await event.userChoice
      if (choice.outcome === 'accepted') installed.value = true
      return true
    } catch {
      return false
    } finally {
      installing.value = false
    }
  }

  function dismissUpdate() {
    dismissedWorker.value = waiting.value
  }

  function update() {
    const worker = registration?.waiting
    if (!worker || updating.value) return
    updating.value = true
    updateFailed.value = false
    requestedWorker = worker
    try {
      worker.postMessage({ type: 'SKIP_WAITING' })
      updateTimeout = setTimeout(() => {
        updating.value = false
        updateFailed.value = true
      }, 10000)
    } catch {
      updating.value = false
      updateFailed.value = true
    }
  }

  if (!import.meta.dev && window.isSecureContext && 'serviceWorker' in navigator) {
    window.addEventListener('beforeinstallprompt', (event) => {
      event.preventDefault()
      installEvent.value = event as InstallPromptEvent
    })
    window.addEventListener('appinstalled', () => {
      installed.value = true
      installEvent.value = undefined
    })
    display.addEventListener('change', ({ matches }) => {
      if (matches) installed.value = true
    })
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (requestedWorker && navigator.serviceWorker.controller === requestedWorker) {
        clearTimeout(updateTimeout)
        requestedWorker = undefined
        window.location.reload()
      } else {
        waiting.value = registration?.waiting ?? undefined
      }
    })
    void navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).then((workerRegistration) => {
      registration = workerRegistration
      ready.value = true
      waiting.value = registration.waiting ?? undefined
      function watchInstalling() {
        const worker = workerRegistration.installing
        worker?.addEventListener('statechange', () => {
          if (worker.state === 'installed') waiting.value = workerRegistration.waiting ?? undefined
        })
      }
      workerRegistration.addEventListener('updatefound', watchInstalling)
      watchInstalling()
      function checkForUpdate() {
        if (document.visibilityState === 'visible' && navigator.onLine && !workerRegistration.installing) {
          void workerRegistration.update().catch(() => {})
        }
      }
      document.addEventListener('visibilitychange', checkForUpdate)
      window.addEventListener('online', checkForUpdate)
      window.setInterval(checkForUpdate, 3600000)
    }).catch(error => console.warn('Could not register the HR365° service worker', error))
  }

  return {
    provide: {
      hr365Pwa: reactive({
        installed,
        canPrompt: computed(() => Boolean(installEvent.value)),
        canInstall: computed(() => !installed.value && (installing.value || Boolean(installEvent.value) || (ready.value && (android || ios)))),
        installing,
        showUpdate: computed(() => Boolean(waiting.value && waiting.value !== dismissedWorker.value)),
        dismissUpdate,
        updating,
        updateFailed,
        ios,
        install,
        update
      })
    }
  }
})
