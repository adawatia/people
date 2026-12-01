import { getRouterParam, proxyRequest } from 'h3'

/**
 * Direct pass-through proxy for `/api/v1/**` to FastAPI (`hrmsApiBase`).
 *
 * Supports internal direct API clients when the reverse proxy forwards traffic
 * to Nuxt. ERP clients use the separate `/erp/**` pass-through route.
 */
export default defineEventHandler((event) => {
  const path = getRouterParam(event, 'path') || ''
  const base = useRuntimeConfig(event).hrmsApiBase.replace(/\/$/, '')
  const search = event.node.req.url?.includes('?') ? event.node.req.url.slice(event.node.req.url.indexOf('?')) : ''
  return proxyRequest(event, `${base}/api/v1/${path.replace(/^\//, '')}${search}`)
})
