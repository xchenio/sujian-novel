import { defineEventHandler, setHeader } from 'h3'

const NOINDEX_PREFIXES = ['/admin', '/studio', '/auth']

export default defineEventHandler((event) => {
  setHeader(event, 'X-Content-Type-Options', 'nosniff')
  setHeader(event, 'X-Frame-Options', 'SAMEORIGIN')
  setHeader(event, 'Referrer-Policy', 'strict-origin-when-cross-origin')
  setHeader(event, 'Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=(), usb=()')
  setHeader(event, 'X-Permitted-Cross-Domain-Policies', 'none')
  setHeader(event, 'Cross-Origin-Opener-Policy', 'same-origin-allow-popups')

  const path = event.path || ''
  if (NOINDEX_PREFIXES.some((prefix) => path === prefix || path.startsWith(`${prefix}/`) || path.startsWith(`${prefix}?`))) {
    setHeader(event, 'X-Robots-Tag', 'noindex, nofollow, noarchive')
  }
})
