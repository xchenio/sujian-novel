// Client-side failure memory & temporary circuit breaker for Qiniu CDN fallback
const failedLocalPaths = new Set<string>()
let cdnFailStreak = 0
let cdnBrokenUntil = 0
const CDN_CIRCUIT_MS = 5 * 60 * 1000 // 5 minutes temporary degradation after consecutive CDN errors

export function useMediaUrl() {
  const { storage } = useSiteConfig()
  const breakerTick = useState<number>('media_cdn_breaker_tick', () => 0)

  function isCdnTemporarilyDisabled(): boolean {
    if (!import.meta.client) return false
    return Date.now() < cdnBrokenUntil
  }

  function buildQiniuUrl(rawUrl: string): string {
    const clean = (rawUrl || '').trim()
    if (!clean.startsWith('/uploads/')) return clean
    const cfg = storage.value
    const domain = (cfg.qiniu_domain || '').trim().replace(/\/+$/, '')
    if (!cfg.qiniu_enabled || !domain) return clean
    const rel = clean.slice('/uploads/'.length).replace(/^\/+/, '')
    const prefix = (cfg.qiniu_key_prefix || '').trim().replace(/^\/+|\/+$/g, '')
    const key = prefix ? `${prefix}/${rel}` : rel
    const suffix = (cfg.qiniu_style_suffix || '').trim()
    return `${domain}/${key}${suffix}`
  }

  function resolveMediaUrl(rawUrl?: string | null): string {
    // Access reactive tick so active SmartImg instances re-evaluate if circuit trips
    void breakerTick.value
    const clean = (rawUrl || '').trim()
    if (!clean) return ''
    if (!clean.startsWith('/uploads/')) return clean
    if (isCdnTemporarilyDisabled() || failedLocalPaths.has(clean)) {
      return clean
    }
    return buildQiniuUrl(clean)
  }

  function getLocalFallbackUrl(rawUrl?: string | null): string {
    return (rawUrl || '').trim()
  }

  function isQiniuUrl(url: string): boolean {
    const domain = (storage.value.qiniu_domain || '').trim().replace(/\/+$/, '')
    return Boolean(domain && url.startsWith(domain))
  }

  function markMediaFailed(rawUrl?: string | null, failedSrc?: string) {
    const clean = (rawUrl || '').trim()
    if (!clean.startsWith('/uploads/')) return
    failedLocalPaths.add(clean)
    if (failedSrc && isQiniuUrl(failedSrc)) {
      cdnFailStreak += 1
      if (cdnFailStreak >= 3) {
        cdnBrokenUntil = Date.now() + CDN_CIRCUIT_MS
        breakerTick.value += 1
      }
    }
  }

  function markMediaLoaded(loadedSrc?: string) {
    if (loadedSrc && isQiniuUrl(loadedSrc)) {
      cdnFailStreak = 0
    }
  }

  function resetMediaFallback() {
    failedLocalPaths.clear()
    cdnFailStreak = 0
    cdnBrokenUntil = 0
    breakerTick.value += 1
  }

  return {
    resolveMediaUrl,
    getLocalFallbackUrl,
    isQiniuUrl,
    markMediaFailed,
    markMediaLoaded,
    resetMediaFallback,
  }
}
