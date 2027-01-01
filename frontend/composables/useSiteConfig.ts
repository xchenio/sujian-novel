export interface SiteInfoConfig {
  site_name: string
  site_url: string
  seo_keywords: string
  hero_eyebrow: string
  hero_title: string
  tagline: string
  description: string
  announcement: string
  footer_text: string
  icp_number: string
  public_security_number: string
  single_label: string
  collection_label: string
  single_description: string
  collection_description: string
  launch_date: string
  chronicle_quote: string
  enable_hitokoto: boolean
  quote_refresh_hours: number
  chronicle_presets: string[]
  home_page_size: number
  summary_max_length: number
  logo_type: 'text' | 'image'
  logo_text: string
  logo_image_url: string
  favicon_url: string
}

const DEFAULT_SITE_INFO: SiteInfoConfig = {
  site_name: '素笺文学',
  site_url: '',
  seo_keywords: '现代文学,原创小说,短篇小说,连载小说,散文集,在线阅读',
  hero_eyebrow: 'MODERN LITERARY SPACE',
  hero_title: '',
  tagline: '安静阅读，自由写作',
  description: '轻量、纯粹的现代小说与文学阅读空间，收录单篇与连载集。',
  announcement: '',
  footer_text: '素笺文学 · 安静阅读，自由写作',
  icp_number: '',
  public_security_number: '',
  single_label: '单篇',
  collection_label: '集',
  single_description: '独立成篇的短篇小说、散文与随笔，片刻即可读完。',
  collection_description: '长篇连载、散文集与系列故事合集，适合慢慢翻阅。',
  launch_date: '2026-12-20',
  chronicle_quote: '',
  enable_hitokoto: true,
  quote_refresh_hours: 1,
  chronicle_presets: [
    '今日无事，宜泡一盏清茶，读半卷闲书。',
    '凡是被认真记住的夜晚，都不会真正过去。',
    '好文字不必喧哗，只需留一盏不刺眼的灯。',
    '把未说完的故事，慢慢安放进纸页里。',
    '行至中途，不妨停下来读一段别人的风景。',
    '灯下读几页故事，把喧嚣留在门外。',
  ],
  home_page_size: 10,
  summary_max_length: 200,
  logo_type: 'text',
  logo_text: '笺',
  logo_image_url: '',
  favicon_url: '',
}

export interface SiteFeaturesConfig {
  allow_registration: boolean
  allow_comments: boolean
  allow_custom_tags: boolean
  show_home_chronicle: boolean
  review_published_body_edit: boolean
  review_published_meta_edit: boolean
}

const DEFAULT_FEATURES: SiteFeaturesConfig = {
  allow_registration: true,
  allow_comments: true,
  allow_custom_tags: true,
  show_home_chronicle: true,
  review_published_body_edit: true,
  review_published_meta_edit: true,
}

export interface SiteStorageConfig {
  qiniu_enabled: boolean
  qiniu_domain: string
  qiniu_key_prefix: string
  qiniu_style_suffix: string
}

const DEFAULT_STORAGE: SiteStorageConfig = {
  qiniu_enabled: false,
  qiniu_domain: '',
  qiniu_key_prefix: '',
  qiniu_style_suffix: '',
}

export interface SiteSecurityConfig {
  captcha_provider: 'none' | 'math' | 'turnstile'
  captcha_on_register: boolean
  captcha_on_comment: boolean
  turnstile_site_key: string
}

const DEFAULT_SECURITY: SiteSecurityConfig = {
  captcha_provider: 'math',
  captcha_on_register: true,
  captcha_on_comment: false,
  turnstile_site_key: '',
}

export function useSiteConfig() {
  const siteInfo = useState<SiteInfoConfig>('site_info_config', () => ({ ...DEFAULT_SITE_INFO }))
  const features = useState<SiteFeaturesConfig>('site_features_config', () => ({ ...DEFAULT_FEATURES }))
  const storage = useState<SiteStorageConfig>('site_storage_config', () => ({ ...DEFAULT_STORAGE }))
  const security = useState<SiteSecurityConfig>('site_security_config', () => ({ ...DEFAULT_SECURITY }))
  const loaded = useState<boolean>('site_info_loaded', () => false)
  const { request } = useApi()

  async function fetchSiteConfig(force = false): Promise<SiteInfoConfig> {
    if (loaded.value && !force) return siteInfo.value
    try {
      const res = await request<{
        site_info: Partial<SiteInfoConfig>
        features?: Partial<SiteFeaturesConfig>
        storage?: Partial<SiteStorageConfig>
        security?: Partial<SiteSecurityConfig>
      }>('/public/site', {}, false)
      if (res?.site_info) {
        siteInfo.value = { ...DEFAULT_SITE_INFO, ...res.site_info }
      }
      if (res?.features) {
        features.value = { ...DEFAULT_FEATURES, ...res.features }
      }
      if (res?.storage) {
        storage.value = { ...DEFAULT_STORAGE, ...res.storage }
      }
      if (res?.security) {
        security.value = { ...DEFAULT_SECURITY, ...res.security }
      }
    } catch {
      // Keep defaults on error
    } finally {
      loaded.value = true
    }
    return siteInfo.value
  }

  const singleLabel = computed(() => siteInfo.value.single_label?.trim() || '单篇')
  const collectionLabel = computed(() => siteInfo.value.collection_label?.trim() || '集')
  const singleDescription = computed(() => (siteInfo.value.single_description ?? '').trim())
  const collectionDescription = computed(() => (siteInfo.value.collection_description ?? '').trim())
  const summaryMaxLength = computed(() =>
    Math.max(20, Math.min(2000, Number(siteInfo.value.summary_max_length || 200))),
  )

  return {
    siteInfo,
    features,
    storage,
    security,
    singleLabel,
    collectionLabel,
    singleDescription,
    collectionDescription,
    summaryMaxLength,
    fetchSiteConfig,
  }
}
