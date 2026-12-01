import { proxyRequest } from 'h3'

/** Forward ERP endpoints and documentation, preserving the signed path and query. */
export default defineEventHandler((event) => {
  const base = useRuntimeConfig(event).hrmsApiBase.replace(/\/$/, '')
  return proxyRequest(event, `${base}${event.node.req.url || '/erp/'}`)
})
