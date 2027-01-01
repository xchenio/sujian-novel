import { defineEventHandler, proxyRequest, sendRedirect, setHeader } from 'h3'

function buildSvgStamp(rawText: string): string {
  const text = (rawText || '笺').trim().slice(0, 2) || '笺'
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
  const fontSize = text.length > 1 ? 26 : 36
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">` +
    `<rect width="64" height="64" rx="14" fill="#1f1d1a"/>` +
    `<text x="32" y="34" text-anchor="middle" dominant-baseline="central" fill="#faf8f5" ` +
    `font-family="'Noto Serif SC','Songti SC',serif" font-weight="600" font-size="${fontSize}">${escaped}</text>` +
    `</svg>`
  )
}

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  let logoText = '笺'
  let iconUrl = ''

  try {
    const res = await $fetch<{
      site_info?: {
        site_name?: string
        logo_type?: string
        logo_text?: string
        logo_image_url?: string
        favicon_url?: string
      }
    }>(`${config.apiBase}/api/v1/public/site`, { timeout: 2500 })

    const info = res?.site_info
    if (info) {
      const customFav = (info.favicon_url || '').trim()
      const imgLogo = info.logo_type === 'image' ? (info.logo_image_url || '').trim() : ''
      iconUrl = customFav || imgLogo
      logoText = (info.logo_text || '').trim() || (info.site_name || '素').trim().slice(0, 1) || '笺'
    }
  } catch {
    // Fallback to default SVG seal
  }

  setHeader(event, 'Cache-Control', 'public, max-age=300')

  if (iconUrl) {
    if (iconUrl.startsWith('/uploads/')) {
      return proxyRequest(event, `${config.apiBase}${iconUrl}`)
    }
    if (iconUrl.startsWith('http://') || iconUrl.startsWith('https://')) {
      return sendRedirect(event, iconUrl, 302)
    }
  }

  setHeader(event, 'Content-Type', 'image/svg+xml; charset=utf-8')
  return buildSvgStamp(logoText)
})
