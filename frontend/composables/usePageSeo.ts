export interface PageSeoInput {
  title: string
  description?: string
  keywords?: string
  image?: string | null
  type?: 'website' | 'article' | 'book' | 'profile'
  path?: string
  noindex?: boolean
  publishedTime?: string | null
  modifiedTime?: string | null
  authorName?: string | null
  jsonLd?: Record<string, any> | null
}

export function usePageSeo(getter: () => PageSeoInput) {
  const route = useRoute()
  const { siteInfo } = useSiteConfig()
  const { resolveMediaUrl } = useMediaUrl()
  const reqUrl = useRequestURL()

  const origin = computed(() => {
    const configured = (siteInfo.value.site_url || '').trim().replace(/\/+$/, '')
    if (configured.startsWith('http://') || configured.startsWith('https://')) {
      return configured
    }
    return `${reqUrl.protocol}//${reqUrl.host}`
  })

  function toAbsoluteUrl(url?: string | null): string | undefined {
    const resolved = resolveMediaUrl(url)
    if (!resolved) return undefined
    if (resolved.startsWith('http://') || resolved.startsWith('https://')) return resolved
    if (resolved.startsWith('/')) return `${origin.value}${resolved}`
    return undefined
  }

  useHead(() => {
    const cfg = getter()
    const siteName = siteInfo.value.site_name || '素笺文学'
    const canonicalPath = cfg.path || route.path || '/'
    const canonicalUrl = `${origin.value}${canonicalPath.startsWith('/') ? canonicalPath : `/${canonicalPath}`}`
    const desc = (cfg.description || siteInfo.value.description || siteInfo.value.tagline || '').trim().slice(0, 180)
    const keywords = (cfg.keywords || siteInfo.value.seo_keywords || '').trim()
    const ogImage = toAbsoluteUrl(
      cfg.image || (siteInfo.value.logo_type === 'image' ? siteInfo.value.logo_image_url : undefined),
    )

    const meta: Array<Record<string, string>> = [
      { name: 'description', content: desc },
      { property: 'og:site_name', content: siteName },
      { property: 'og:locale', content: 'zh_CN' },
      { property: 'og:type', content: cfg.type || 'website' },
      { property: 'og:title', content: cfg.title },
      { property: 'og:description', content: desc },
      { property: 'og:url', content: canonicalUrl },
      { name: 'twitter:card', content: ogImage ? 'summary_large_image' : 'summary' },
      { name: 'twitter:title', content: cfg.title },
      { name: 'twitter:description', content: desc },
    ]

    if (keywords) {
      meta.push({ name: 'keywords', content: keywords })
    }
    if (ogImage) {
      meta.push({ property: 'og:image', content: ogImage })
      meta.push({ name: 'twitter:image', content: ogImage })
    }
    if (cfg.publishedTime) {
      meta.push({ property: 'article:published_time', content: cfg.publishedTime })
    }
    if (cfg.modifiedTime) {
      meta.push({ property: 'article:modified_time', content: cfg.modifiedTime })
    }
    if (cfg.authorName) {
      meta.push({ name: 'author', content: cfg.authorName })
    }
    if (cfg.noindex) {
      meta.push({ name: 'robots', content: 'noindex, nofollow' })
    }

    const script: Array<Record<string, string>> = []
    if (cfg.jsonLd) {
      const ld = { ...cfg.jsonLd }
      if (!ld.url) ld.url = canonicalUrl
      if (ogImage && !ld.image) ld.image = ogImage
      script.push({
        type: 'application/ld+json',
        innerHTML: JSON.stringify(ld),
      })
    }

    return {
      title: cfg.title,
      link: [{ rel: 'canonical', href: canonicalUrl }],
      meta,
      script,
    }
  })
}
