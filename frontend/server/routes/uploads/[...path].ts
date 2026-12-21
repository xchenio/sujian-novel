import { createError, defineEventHandler, proxyRequest } from 'h3'

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const rawPath = String(event.context.params?.path || '')
  const decoded = decodeURIComponent(rawPath)
  if (!decoded || decoded.includes('..') || decoded.includes('\\') || decoded.includes('\0')) {
    throw createError({ statusCode: 400, statusMessage: 'Invalid upload path' })
  }
  const target = `${config.apiBase}/uploads/${rawPath}`
  return proxyRequest(event, target)
})
