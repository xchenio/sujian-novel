import { defineEventHandler, proxyRequest } from 'h3'

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const path = event.context.params?.path || ''
  const query = event.path.includes('?') ? event.path.slice(event.path.indexOf('?')) : ''
  const target = `${config.apiBase}/api/v1/${path}${query}`
  return proxyRequest(event, target)
})
