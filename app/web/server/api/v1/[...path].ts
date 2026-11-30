import { getRouterParam, proxyRequest } from 'h3'

/**
 * Direct pass-through proxy for `/api/v1/**` to FastAPI (`hrmsApiBase`).
 *
 * Ensures machine-to-machine ERP integration endpoints (`/api/v1/integrations/erp/**`)
 * and direct API clients work even when the reverse proxy forwards all traffic
 * to the Nuxt server, while preserving raw request bodies and HMAC headers.
 */
export default defineEventHandler((event) => {
  const path = getRouterParam(event, 'path') || ''
  const base = useRuntimeConfig(event).hrmsApiBase.replace(/\/$/, '')
  const search = event.node.req.url?.includes('?') ? event.node.req.url.slice(event.node.req.url.indexOf('?')) : ''
  return proxyRequest(event, `${base}/api/v1/${path.replace(/^\//, '')}${search}`)
})
