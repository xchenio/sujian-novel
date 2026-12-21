import { defineEventHandler, getRequestURL, setHeader } from 'h3'

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const reqUrl = getRequestURL(event)
  let origin = `${reqUrl.protocol}//${reqUrl.host}`

  try {
    const siteRes = await $fetch<{ site_info?: { site_url?: string } }>(`${config.apiBase}/api/v1/public/site`)
    const configured = (siteRes?.site_info?.site_url || '').trim().replace(/\/+$/, '')
    if (configured.startsWith('http://') || configured.startsWith('https://')) {
      origin = configured
    }
  } catch {
    // Fallback to request origin
  }

  const lines = [
    'User-agent: *',
    'Allow: /',
    'Disallow: /admin',
    'Disallow: /studio',
    'Disallow: /auth',
    'Disallow: /api/',
    '',
    `Sitemap: ${origin}/sitemap.xml`,
    '',
  ]

  setHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  setHeader(event, 'Cache-Control', 'public, max-age=1800')
  return lines.join('\n')
})
