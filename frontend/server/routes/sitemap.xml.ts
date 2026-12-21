import { defineEventHandler, getRequestURL, setHeader } from 'h3'

interface SitemapWork {
  id: number
  work_type: 'single' | 'collection'
  lastmod?: string | null
}

interface SitemapChapter {
  id: number
  work_id: number
  lastmod?: string | null
}

interface SitemapAuthor {
  id: number
  lastmod?: string | null
}

interface SitemapPayload {
  site_url?: string
  works?: SitemapWork[]
  chapters?: SitemapChapter[]
  authors?: SitemapAuthor[]
}

function escapeXml(str: string): string {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;')
}

function urlNode(loc: string, lastmod?: string | null, changefreq = 'weekly', priority = '0.7'): string {
  const mod = lastmod ? `<lastmod>${escapeXml(lastmod)}</lastmod>` : ''
  return `  <url><loc>${escapeXml(loc)}</loc>${mod}<changefreq>${changefreq}</changefreq><priority>${priority}</priority></url>`
}

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const reqUrl = getRequestURL(event)
  let origin = `${reqUrl.protocol}//${reqUrl.host}`

  let payload: SitemapPayload = {}
  try {
    payload = await $fetch<SitemapPayload>(`${config.apiBase}/api/v1/public/sitemap-data`)
    const configured = (payload.site_url || '').trim().replace(/\/+$/, '')
    if (configured.startsWith('http://') || configured.startsWith('https://')) {
      origin = configured
    }
  } catch {
    payload = {}
  }

  const nowIso = new Date().toISOString()
  const nodes: string[] = [
    urlNode(`${origin}/`, nowIso, 'daily', '1.0'),
    urlNode(`${origin}/singles`, nowIso, 'daily', '0.8'),
    urlNode(`${origin}/collections`, nowIso, 'daily', '0.8'),
  ]

  for (const w of payload.works || []) {
    const path = w.work_type === 'single' ? `/singles/${w.id}` : `/collections/${w.id}`
    nodes.push(urlNode(`${origin}${path}`, w.lastmod, 'weekly', '0.8'))
  }

  for (const ch of payload.chapters || []) {
    nodes.push(urlNode(`${origin}/collections/${ch.work_id}/chapters/${ch.id}`, ch.lastmod, 'monthly', '0.7'))
  }

  for (const a of payload.authors || []) {
    nodes.push(urlNode(`${origin}/author/${a.id}`, a.lastmod, 'weekly', '0.6'))
  }

  const xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...nodes,
    '</urlset>',
  ].join('\n')

  setHeader(event, 'Content-Type', 'application/xml; charset=utf-8')
  setHeader(event, 'Cache-Control', 'public, max-age=600')
  return xml
})
