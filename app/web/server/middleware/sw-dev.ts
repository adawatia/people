/**
 * In development, `@vite-pwa/nuxt` is disabled (`devOptions.enabled: false`),
 * so `/sw.js` does not exist and falls through to Vue Router, logging a
 * `VUE_ROUTER_R0004` warning whenever a browser checks a previously registered
 * service worker. Serving a self-unregistering worker in dev silences the
 * warning and cleans up stale registrations without affecting production builds.
 */
export default defineEventHandler((event) => {
  if (import.meta.dev && getRequestURL(event).pathname === '/sw.js') {
    setHeader(event, 'content-type', 'application/javascript; charset=utf-8')
    setHeader(event, 'cache-control', 'no-store')
    return 'self.addEventListener("install", () => self.skipWaiting()); self.addEventListener("activate", () => self.registration.unregister());'
  }
})
