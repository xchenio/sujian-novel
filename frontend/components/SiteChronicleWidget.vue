<template>
  <section class="space-y-2.5 pt-2 sm:space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <span class="inline-block h-1.5 w-1.5 rounded-full bg-emerald-600/80" />
        <h2 class="font-serif text-sm font-semibold text-ink-900 sm:text-base">站点纪事</h2>
      </div>
      <div class="flex items-center gap-2 text-[11px] text-ink-400 sm:gap-3 sm:text-xs">
        <span>共创作 <strong class="font-medium text-ink-700">{{ formatWords(stats.total_words) }}</strong></span>
        <span>·</span>
        <span>获赞 <strong class="font-medium text-ink-700">{{ formatCount(stats.likes_total) }}</strong></span>
      </div>
    </div>

    <!-- Mobile: Compact 2-column single row (Left calendar + Right 6-stat grid, no clock) -->
    <!-- Desktop (lg+): Full 3-column bento (Left calendar + Center 6 cards + Right ink ring clock) -->
    <div class="grid grid-cols-12 gap-2.5 lg:gap-3.5">
      <!-- Left: Paper Desk Calendar & Daily Literary Quote -->
      <div class="col-span-5 flex flex-col justify-between rounded-2xl border border-paper-300/80 bg-white p-3 sm:p-4 lg:col-span-4 lg:p-5">
        <div class="flex items-center justify-between gap-1 text-[11px] lg:text-xs">
          <span class="truncate tracking-wide text-ink-400">
            <span class="lg:hidden">{{ shortYearMonth }}</span>
            <span class="hidden lg:inline">{{ yearMonthLabel }}</span>
          </span>
          <span
            class="shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-medium lg:px-2.5 lg:text-[11px]"
            :class="isWeekend ? 'bg-amber-50 text-amber-800' : 'bg-paper-200 text-ink-600'"
          >
            <span class="lg:hidden">{{ weekdayShort }}</span>
            <span class="hidden lg:inline">{{ weekdayFull }}</span>
          </span>
        </div>

        <div class="my-auto flex items-center gap-2.5 py-3 lg:my-4 lg:gap-4 lg:py-0">
          <div class="font-serif text-4xl font-semibold leading-none tracking-tight text-ink-900 tabular-nums lg:text-5xl">
            {{ dayNum }}
          </div>
          <div class="h-8 w-px bg-paper-300/90 lg:h-10" />
          <div class="min-w-0">
            <div class="truncate font-serif text-xs font-semibold text-ink-800 sm:text-sm">{{ timeGreeting }}</div>
            <div class="mt-0.5 truncate text-[10px] text-ink-400 lg:mt-1 lg:text-xs">{{ daySubtitle }}</div>
          </div>
        </div>

        <div class="border-t border-paper-200/80 pt-2.5 lg:space-y-3 lg:border-t-0 lg:pt-0">
          <button
            type="button"
            title="点击换一句"
            :disabled="loadingQuote"
            class="group hidden w-full rounded-xl border border-paper-200/80 bg-paper-100/80 px-3.5 py-2.5 text-left font-serif text-xs leading-relaxed text-ink-600 transition hover:border-paper-300 hover:bg-paper-100 disabled:opacity-70 lg:block"
            @click="loadQuote(true)"
          >
            <span class="line-clamp-3">{{ displayQuote }}</span>
            <span
              v-if="quoteSource"
              class="mt-1 block truncate text-right font-sans text-[10px] text-ink-400"
            >
              —— {{ quoteSource }}
            </span>
          </button>
          <div class="flex items-center justify-between gap-1 text-[10px] text-ink-400 lg:text-[11px]">
            <span class="truncate">始于 {{ formattedLaunchDate }}</span>
            <span class="shrink-0">第 {{ runningDays }} 天</span>
          </div>
        </div>
      </div>

      <!-- Center: 6 Independent Bento Stat Cards (2x3 on mobile, 3x2 on desktop) -->
      <div class="col-span-7 grid grid-cols-2 gap-2 lg:col-span-5 lg:grid-cols-3 lg:gap-2.5">
        <div
          v-for="tile in statTiles"
          :key="tile.label"
          class="flex flex-col justify-between rounded-xl border border-paper-300/80 bg-white px-2.5 py-2 transition hover:border-ink-400/60 sm:px-3 sm:py-2.5 lg:rounded-2xl lg:p-3.5"
        >
          <div class="flex items-center justify-between gap-1">
            <span class="truncate text-[10px] text-ink-400 lg:text-[11px]">{{ tile.label }}</span>
            <span
              class="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-md lg:h-7 lg:w-7 lg:rounded-lg"
              :class="tile.iconBg"
            >
              <component :is="tile.icon" class="h-3 w-3 lg:h-3.5 lg:w-3.5" :class="tile.iconColor" />
            </span>
          </div>
          <div class="mt-1.5 flex items-baseline gap-0.5 lg:mt-3 lg:gap-1">
            <span class="font-serif text-base font-semibold leading-none tracking-tight text-ink-900 tabular-nums sm:text-lg lg:text-2xl">
              {{ tile.value }}
            </span>
            <span class="text-[10px] text-ink-400 lg:text-[11px]">{{ tile.unit }}</span>
          </div>
        </div>
      </div>

      <!-- Right: Desktop-only Minimalist Concentric Ink Ring Clock -->
      <div class="hidden flex-col items-center justify-between rounded-2xl border border-paper-300/80 bg-white p-5 lg:col-span-3 lg:flex">
        <div class="flex w-full items-center justify-between text-[11px] text-ink-400">
          <span>当下时刻</span>
          <span class="tabular-nums">今日已过 {{ dayProgressPct }}%</span>
        </div>

        <div class="relative my-2 flex h-36 w-36 items-center justify-center">
          <svg viewBox="0 0 180 180" class="h-full w-full -rotate-90">
            <defs>
              <linearGradient id="clockRingHour" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#fb7185" />
                <stop offset="100%" stop-color="#e11d48" />
              </linearGradient>
              <linearGradient id="clockRingMin" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#fbbf24" />
                <stop offset="100%" stop-color="#f59e0b" />
              </linearGradient>
              <linearGradient id="clockRingSec" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#34d399" />
                <stop offset="100%" stop-color="#10b981" />
              </linearGradient>
            </defs>

            <circle cx="90" cy="90" r="74" fill="none" stroke="rgba(244, 63, 94, 0.12)" stroke-width="6" />
            <circle cx="90" cy="90" r="61" fill="none" stroke="rgba(245, 158, 11, 0.14)" stroke-width="5.5" />
            <circle cx="90" cy="90" r="48" fill="none" stroke="rgba(16, 185, 129, 0.13)" stroke-width="5" />

            <circle
              cx="90"
              cy="90"
              r="74"
              fill="none"
              stroke="url(#clockRingHour)"
              stroke-width="6"
              stroke-linecap="round"
              :stroke-dasharray="CIRC_H"
              :stroke-dashoffset="dashHour"
              class="transition-[stroke-dashoffset] duration-500 ease-out"
            />
            <circle
              cx="90"
              cy="90"
              r="61"
              fill="none"
              stroke="url(#clockRingMin)"
              stroke-width="5.5"
              stroke-linecap="round"
              :stroke-dasharray="CIRC_M"
              :stroke-dashoffset="dashMinute"
              class="transition-[stroke-dashoffset] duration-500 ease-out"
            />
            <circle
              cx="90"
              cy="90"
              r="48"
              fill="none"
              stroke="url(#clockRingSec)"
              stroke-width="5"
              stroke-linecap="round"
              :stroke-dasharray="CIRC_S"
              :stroke-dashoffset="dashSecond"
              class="transition-[stroke-dashoffset] duration-300 ease-linear"
            />
          </svg>

          <div class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            <span class="text-[10px] text-ink-400">{{ weekdayShort }}</span>
            <span class="mt-0.5 font-mono text-sm font-semibold tracking-wider text-ink-900 tabular-nums">
              {{ timeText }}
            </span>
            <span class="mt-0.5 text-[10px] text-ink-400">{{ periodLabel }}</span>
          </div>
        </div>

        <div class="flex items-center gap-3 text-[10px] text-ink-400">
          <span class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-rose-400" />时</span>
          <span class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-amber-400" />分</span>
          <span class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-emerald-400" />秒</span>
        </div>
      </div>

      <!-- Mobile-only Full-Width Paper Slip for Daily Literary Quote -->
      <button
        type="button"
        title="点击换一句"
        :disabled="loadingQuote"
        class="col-span-12 block w-full rounded-2xl border border-paper-300/80 bg-white px-3.5 py-3 text-left transition hover:border-ink-400/60 active:bg-paper-50 disabled:opacity-70 lg:hidden"
        @click="loadQuote(true)"
      >
        <div class="flex items-start gap-2.5">
          <span class="mt-1.5 h-3.5 w-0.5 shrink-0 rounded-full bg-emerald-600/50" />
          <div class="min-w-0 flex-1">
            <p class="font-serif text-xs leading-relaxed text-ink-700">
              {{ displayQuote }}
            </p>
            <div class="mt-1.5 flex items-center justify-end gap-2 text-[10px] text-ink-400">
              <span v-if="quoteSource" class="min-w-0 truncate">—— {{ quoteSource }}</span>
              <span v-if="quoteSource" class="h-2.5 w-px shrink-0 bg-paper-300/90" />
              <span class="inline-flex shrink-0 items-center gap-1 text-ink-400">
                <RefreshCw class="h-2.5 w-2.5" :class="loadingQuote ? 'animate-spin text-ink-600' : ''" />
                <span>{{ loadingQuote ? '切换中' : '换一句' }}</span>
              </span>
            </div>
          </div>
        </div>
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { BookOpen, CalendarDays, Clock, Eye, MessageSquareText, RefreshCw, Users } from 'lucide-vue-next'
import type { PublicSiteStats } from '~/types'

const props = defineProps<{
  stats: PublicSiteStats
  launchDate?: string
  customQuote?: string
  presets?: string[]
  refreshHours?: number
}>()

const { request } = useApi()
const QUOTE_STORAGE_KEY = 'sujian_chronicle_quote_v1'
const CIRC_H = 2 * Math.PI * 74
const CIRC_M = 2 * Math.PI * 61
const CIRC_S = 2 * Math.PI * 48

const WEEKDAYS_FULL = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
const WEEKDAYS_SHORT = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

const FALLBACK_QUOTES = [
  '今日无事，宜泡一盏清茶，读半卷闲书。',
  '凡是被认真记住的夜晚，都不会真正过去。',
  '好文字不必喧哗，只需留一盏不刺眼的灯。',
  '把未说完的故事，慢慢安放进纸页里。',
  '行至中途，不妨停下来读一段别人的风景。',
  '灯下读几页故事，把喧嚣留在门外。',
]

const now = ref<Date | null>(null)
const liveQuote = ref('')
const quoteSource = ref('')
const lastFetchedAt = ref(0)
const loadingQuote = ref(false)
let clockTimer: ReturnType<typeof setInterval> | null = null

const refreshIntervalMs = computed(() => Math.max(1, Number(props.refreshHours || 1)) * 3600 * 1000)

const presetPool = computed(() => {
  const list = (props.presets || []).map((s) => s.trim()).filter(Boolean)
  return list.length ? list : FALLBACK_QUOTES
})

function saveQuoteLocally(text: string, source: string, ts: number) {
  if (!import.meta.client) return
  try {
    localStorage.setItem(QUOTE_STORAGE_KEY, JSON.stringify({ text, source, fetchedAt: ts }))
  } catch {
    // ignore storage quota errors
  }
}

function readLocalQuote(): { text: string; source: string; fetchedAt: number } | null {
  if (!import.meta.client) return null
  try {
    const raw = localStorage.getItem(QUOTE_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (parsed && typeof parsed.text === 'string' && parsed.text.trim()) {
      return {
        text: parsed.text.trim(),
        source: String(parsed.source || ''),
        fetchedAt: Number(parsed.fetchedAt || 0),
      }
    }
  } catch {
    // ignore invalid json
  }
  return null
}

async function loadQuote(force = false) {
  if (loadingQuote.value) return
  loadingQuote.value = true
  try {
    const query: Record<string, any> = {}
    if (force) query.force = 'true'
    if (liveQuote.value) query.exclude = liveQuote.value
    const res = await request<{ text: string; source: string }>('/public/quote', { query }, false)
    if (res?.text) {
      liveQuote.value = res.text
      quoteSource.value = res.source || ''
      lastFetchedAt.value = Date.now()
      saveQuoteLocally(liveQuote.value, quoteSource.value, lastFetchedAt.value)
    }
  } catch {
    const pool = presetPool.value.filter((q) => q !== liveQuote.value)
    const target = pool.length ? pool : presetPool.value
    liveQuote.value = target[Math.floor(Math.random() * target.length)]
    quoteSource.value = ''
    lastFetchedAt.value = Date.now()
    saveQuoteLocally(liveQuote.value, '', lastFetchedAt.value)
  } finally {
    loadingQuote.value = false
  }
}

onMounted(() => {
  now.value = new Date()

  // Reuse locally cached quote if still within configured refresh interval (in hours)
  const cached = readLocalQuote()
  if (cached && Date.now() - cached.fetchedAt < refreshIntervalMs.value) {
    liveQuote.value = cached.text
    quoteSource.value = cached.source
    lastFetchedAt.value = cached.fetchedAt
  } else {
    loadQuote(false)
  }

  clockTimer = setInterval(() => {
    now.value = new Date()
    if (
      lastFetchedAt.value > 0 &&
      !loadingQuote.value &&
      Date.now() - lastFetchedAt.value >= refreshIntervalMs.value
    ) {
      loadQuote(false)
    }
  }, 1000)
})

onBeforeUnmount(() => {
  if (clockTimer) clearInterval(clockTimer)
})

const current = computed(() => now.value || new Date())
const isClientReady = computed(() => now.value !== null)

const yearMonthLabel = computed(() => {
  if (!isClientReady.value) return '今日素笺'
  const d = current.value
  return `${d.getFullYear()} 年 ${d.getMonth() + 1} 月`
})

const shortYearMonth = computed(() => {
  if (!isClientReady.value) return '今日'
  const d = current.value
  return `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}`
})

const dayNum = computed(() => {
  if (!isClientReady.value) return '--'
  return String(current.value.getDate()).padStart(2, '0')
})

const weekdayFull = computed(() => (isClientReady.value ? WEEKDAYS_FULL[current.value.getDay()] : '今日'))
const weekdayShort = computed(() => (isClientReady.value ? WEEKDAYS_SHORT[current.value.getDay()] : '今日'))
const isWeekend = computed(() => isClientReady.value && [0, 6].includes(current.value.getDay()))

const periodLabel = computed(() => {
  if (!isClientReady.value) return '阅读中'
  const h = current.value.getHours()
  if (h < 6) return '凌晨'
  if (h < 9) return '清晨'
  if (h < 12) return '上午'
  if (h < 14) return '午间'
  if (h < 18) return '午后'
  if (h < 22) return '晚上'
  return '深夜'
})

const timeGreeting = computed(() => {
  if (!isClientReady.value) return '静心阅读'
  const h = current.value.getHours()
  if (h < 6) return '夜深人静'
  if (h < 9) return '晨光微熹'
  if (h < 12) return '上午安好'
  if (h < 14) return '午间小憩'
  if (h < 18) return '午后慢读'
  if (h < 22) return '灯下读书'
  return '静夜思绪'
})

const daySubtitle = computed(() => {
  if (!isClientReady.value) return '纸短情长，慢读人间'
  return isWeekend.value ? '周末宜读闲书' : '片刻留白时光'
})

const displayQuote = computed(() => {
  if (liveQuote.value) return liveQuote.value
  return presetPool.value[0]
})

const parsedLaunch = computed(() => {
  const raw = (props.launchDate || '').trim()
  const m = raw.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/)
  if (m) {
    return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  }
  const d = current.value
  return new Date(d.getFullYear(), d.getMonth(), d.getDate())
})

const formattedLaunchDate = computed(() => {
  const d = parsedLaunch.value
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}.${mm}.${dd}`
})

const runningDays = computed(() => {
  if (!isClientReady.value) return 1
  const d = current.value
  const todayStart = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const launchStart = parsedLaunch.value.getTime()
  const diff = Math.floor((todayStart - launchStart) / 86400000)
  return Math.max(1, diff === 0 ? 1 : diff)
})

const timeText = computed(() => {
  if (!isClientReady.value) return '--:--:--'
  const d = current.value
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
})

const dayProgressPct = computed(() => {
  if (!isClientReady.value) return 0
  const d = current.value
  const secs = d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds()
  return Math.round((secs / 86400) * 100)
})

const dashHour = computed(() => {
  if (!isClientReady.value) return CIRC_H * 0.75
  const d = current.value
  const pct = (d.getHours() + d.getMinutes() / 60) / 24
  return CIRC_H * (1 - Math.max(0.03, pct))
})

const dashMinute = computed(() => {
  if (!isClientReady.value) return CIRC_M * 0.5
  const d = current.value
  const pct = (d.getMinutes() + d.getSeconds() / 60) / 60
  return CIRC_M * (1 - Math.max(0.03, pct))
})

const dashSecond = computed(() => {
  if (!isClientReady.value) return CIRC_S * 0.3
  const pct = current.value.getSeconds() / 60
  return CIRC_S * (1 - Math.max(0.02, pct))
})

const statTiles = computed(() => [
  {
    label: '运行时间',
    value: runningDays.value.toLocaleString(),
    unit: '天',
    icon: Clock,
    iconBg: 'bg-amber-50',
    iconColor: 'text-amber-700',
  },
  {
    label: '注册作者',
    value: props.stats.users_total.toLocaleString(),
    unit: '位',
    icon: Users,
    iconBg: 'bg-orange-50',
    iconColor: 'text-accent-600',
  },
  {
    label: '浏览总数',
    value: formatCount(props.stats.views_total),
    unit: '次',
    icon: Eye,
    iconBg: 'bg-stone-100',
    iconColor: 'text-stone-700',
  },
  {
    label: '发布作品',
    value: props.stats.works_total.toLocaleString(),
    unit: '部',
    icon: BookOpen,
    iconBg: 'bg-rose-50',
    iconColor: 'text-rose-700',
  },
  {
    label: '本周上新',
    value: props.stats.weekly_published.toLocaleString(),
    unit: '篇',
    icon: CalendarDays,
    iconBg: 'bg-emerald-50',
    iconColor: 'text-emerald-700',
  },
  {
    label: '读者评论',
    value: props.stats.comments_total.toLocaleString(),
    unit: '条',
    icon: MessageSquareText,
    iconBg: 'bg-paper-200',
    iconColor: 'text-ink-700',
  },
])
</script>
