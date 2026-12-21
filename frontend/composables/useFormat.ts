import type { WorkStatus } from '~/types'

export function formatWords(count: number): string {
  if (!count) return '0 字'
  if (count >= 10000) return `${(count / 10000).toFixed(1)} 万字`
  return `${count.toLocaleString()} 字`
}

export function formatCount(count?: number | null): string {
  const n = Number(count || 0)
  if (n >= 10000) return `${(n / 10000).toFixed(1)}万`
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`
  return String(n)
}

export function formatDate(iso?: string | null): string {
  if (!iso) return ''
  // Normalize naive ISO strings from DB as UTC
  const normalized = /([zZ]|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`
  const d = new Date(normalized)
  if (Number.isNaN(d.getTime())) return ''
  const now = Date.now()
  const diffSec = Math.floor((now - d.getTime()) / 1000)
  if (diffSec < 60) return '刚刚'
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)} 分钟前`
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)} 小时前`
  if (diffSec < 86400 * 7) return `${Math.floor(diffSec / 86400)} 天前`
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const curY = new Date().getFullYear()
  return y === curY ? `${m}-${day}` : `${y}-${m}-${day}`
}

export const STATUS_META: Record<WorkStatus, { label: string; cls: string }> = {
  draft: { label: '草稿', cls: 'bg-stone-100 text-stone-600 border-stone-200' },
  pending_review: { label: '待审核', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  published: { label: '已发布', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  rejected: { label: '已退回', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  unpublished: { label: '已下架', cls: 'bg-neutral-100 text-neutral-500 border-neutral-200' },
}

export function statusMeta(status: WorkStatus) {
  return STATUS_META[status] || { label: status, cls: 'bg-stone-100 text-stone-600' }
}
