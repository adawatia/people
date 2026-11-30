import { proxyRequest } from 'h3'

export default defineEventHandler((event) => {
  const base = useRuntimeConfig(event).hrmsApiBase.replace(/\/$/, '')
  return proxyRequest(event, `${base}/openapi.json`)
})
