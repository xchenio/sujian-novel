<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
  <AppToast />
</template>

<script setup lang="ts">
const { fetchMe } = useAuth()
const { siteInfo, fetchSiteConfig } = useSiteConfig()
const { resolveMediaUrl } = useMediaUrl()
await useAsyncData(
  'init-app',
  async () => {
    const [user, site] = await Promise.all([fetchMe(), fetchSiteConfig()])
    return { user, site }
  },
  { server: true },
)

function buildTextFaviconDataUri(rawText: string): string {
  const text = (rawText || '笺').trim().slice(0, 2) || '笺'
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
  const fontSize = text.length > 1 ? 26 : 36
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">` +
    `<rect width="64" height="64" rx="14" fill="#1f1d1a"/>` +
    `<text x="32" y="34" text-anchor="middle" dominant-baseline="central" fill="#faf8f5" ` +
    `font-family="'Noto Serif SC','Songti SC',serif" font-weight="600" font-size="${fontSize}">${escaped}</text>` +
    `</svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

useHead(() => {
  const info = siteInfo.value
  const customFavicon = (info.favicon_url || '').trim()
  const imageLogo = info.logo_type === 'image' ? (info.logo_image_url || '').trim() : ''
  const rawImg = customFavicon || imageLogo

  if (rawImg) {
    const href = resolveMediaUrl(rawImg)
    const lower = href.toLowerCase()
    const type = lower.includes('.png')
      ? 'image/png'
      : lower.includes('.webp')
        ? 'image/webp'
        : lower.includes('.svg')
          ? 'image/svg+xml'
          : lower.includes('.ico')
            ? 'image/x-icon'
            : undefined
    return {
      link: [
        { key: 'site-favicon', rel: 'icon', href, ...(type ? { type } : {}) },
        { key: 'site-shortcut-icon', rel: 'shortcut icon', href },
        { key: 'site-apple-touch-icon', rel: 'apple-touch-icon', href },
      ],
    }
  }

  const stampChar = (info.logo_text || '').trim() || (info.site_name || '素').trim().slice(0, 1) || '笺'
  const svgHref = buildTextFaviconDataUri(stampChar)
  return {
    link: [
      { key: 'site-favicon', rel: 'icon', type: 'image/svg+xml', href: svgHref },
      { key: 'site-shortcut-icon', rel: 'shortcut icon', href: svgHref },
    ],
  }
})
</script>
