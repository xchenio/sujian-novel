import { createError, defineEventHandler, getHeader, readBody } from 'h3'

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const secret = getHeader(event, 'x-revalidate-secret')
  if (!secret || secret !== config.revalidateSecret) {
    throw createError({ statusCode: 403, statusMessage: 'Forbidden' })
  }
  const body = await readBody<{ paths?: string[] }>(event)
  const paths = body?.paths || []
  try {
    const cache = useStorage('cache')
    const keys = await cache.getKeys('nitro:routes')
    for (const key of keys) {
      if (paths.length === 0 || paths.some((p) => key.includes(p.replace(/\//g, ':')))) {
        await cache.removeItem(key)
      }
    }
  } catch {
    // Cache storage not enabled in dev mode
  }
  return { revalidated: true, paths }
})
