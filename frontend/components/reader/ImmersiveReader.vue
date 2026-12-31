<template>
  <div
    class="reader-shell relative min-h-dvh pb-28"
    :data-reader-theme="settings.theme"
    :style="{
      '--r-font-size': `${settings.fontSize}px`,
      '--r-line-height': String(settings.lineHeight),
    }"
  >
    <!-- Ultra-thin Top Reading Progress Bar -->
    <div class="fixed inset-x-0 top-0 z-50 h-0.5 bg-transparent">
      <div
        class="h-full transition-[width] duration-150"
        :style="{ width: `${Math.round(scrollRatio * 100)}%`, backgroundColor: 'var(--r-accent)' }"
      />
    </div>

    <!-- Floating Top Navigation Bar (toggles on tap on mobile; visible on scroll top) -->
    <header
      class="fixed inset-x-0 top-0 z-40 border-b backdrop-blur-md transition-transform duration-200 pt-safe"
      :class="barsVisible ? 'translate-y-0' : '-translate-y-full'"
      :style="{ backgroundColor: 'var(--r-surface)', borderColor: 'var(--r-border)' }"
    >
      <div class="mx-auto flex h-13 max-w-3xl items-center justify-between gap-2 px-4 py-2.5">
        <div class="flex min-w-0 items-center gap-1">
          <button
            class="inline-flex min-w-0 items-center gap-1.5 rounded-lg px-2 py-1 text-sm opacity-80 transition hover:bg-black/5 hover:opacity-100"
            @click="goBack"
          >
            <ArrowLeft class="h-4 w-4 shrink-0" />
            <span class="max-w-[110px] truncate sm:max-w-[220px]">{{ backLabel }}</span>
          </button>
          <span class="h-3.5 w-px opacity-20" style="background-color: currentColor" />
          <NuxtLink
            to="/"
            class="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-xs opacity-75 transition hover:bg-black/5 hover:opacity-100"
            aria-label="返回首页"
          >
            <Home class="h-3.5 w-3.5" />
            <span>首页</span>
          </NuxtLink>
        </div>

        <div class="flex shrink-0 items-center gap-1">
          <button
            :disabled="liking"
            class="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs transition hover:bg-black/5 active:scale-95 disabled:opacity-50"
            :style="liked ? { color: 'var(--r-accent)' } : {}"
            :aria-label="liked ? '取消点赞' : '点赞'"
            @click="toggleLike"
          >
            <Heart class="h-4 w-4" :class="liked ? 'fill-current' : ''" />
            <span class="tabular-nums">{{ formatCount(likeCount) }}</span>
          </button>
          <button
            class="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs transition hover:bg-black/5"
            :style="bookmarked ? { color: 'var(--r-accent)' } : {}"
            :aria-label="bookmarked ? '移出书架' : '加入书架'"
            @click="toggleBookmark"
          >
            <Bookmark class="h-4 w-4" :class="bookmarked ? 'fill-current' : ''" />
            <span class="hidden sm:inline">{{ bookmarked ? '已收藏' : '书架' }}</span>
          </button>
          <button
            class="inline-flex h-8 w-8 items-center justify-center rounded-lg transition hover:bg-black/5"
            aria-label="阅读设置"
            @click="openPanel('settings')"
          >
            <Type class="h-4 w-4" />
          </button>
        </div>
      </div>
    </header>

    <!-- Main Literary Canvas (Tap center to toggle mobile chrome) -->
    <article
      class="mx-auto max-w-[68ch] px-5 pt-20 pb-12 sm:px-8 sm:pt-24"
      :class="settings.fontFamily === 'serif' ? 'font-serif' : 'font-sans'"
      @click="handleContentTap"
    >
      <header class="mb-8 border-b pb-6" :style="{ borderColor: 'var(--r-border)' }">
        <div v-if="subtitle" class="mb-2 text-xs tracking-wide" :style="{ color: 'var(--r-muted)' }">
          {{ subtitle }}
        </div>
        <h1 class="font-serif text-2xl font-semibold leading-snug sm:text-3xl">
          {{ title }}
        </h1>
        <div class="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 font-sans text-xs" :style="{ color: 'var(--r-muted)' }">
          <NuxtLink :to="`/author/${author.id}`" class="hover:underline" @click.stop>
            {{ author.nickname }}
          </NuxtLink>
          <span>·</span>
          <span>{{ formatWords(wordCount) }}</span>
          <span>·</span>
          <span>{{ formatCount(localViewCount) }} 浏览</span>
          <span v-if="publishedAt">·</span>
          <span v-if="publishedAt">{{ formatDate(publishedAt) }}</span>
        </div>
      </header>

      <!-- Sanitized Safe HTML Content -->
      <div
        class="reader-prose"
        :class="{ 'indent-paragraphs': settings.paragraphIndent }"
        v-html="contentHtml"
      />

      <!-- Chapter Bottom Navigation (for Collections) -->
      <div
        v-if="workType === 'collection'"
        class="mt-14 grid grid-cols-2 gap-3 border-t pt-8 font-sans"
        :style="{ borderColor: 'var(--r-border)' }"
        @click.stop
      >
        <NuxtLink
          v-if="prevChapter"
          :to="`/collections/${workId}/chapters/${prevChapter.id}`"
          class="flex flex-col rounded-xl border p-3.5 transition hover:opacity-80"
          :style="{ borderColor: 'var(--r-border)', backgroundColor: 'var(--r-card)' }"
        >
          <span class="text-[11px]" :style="{ color: 'var(--r-muted)' }">上一章</span>
          <span class="mt-1 line-clamp-1 text-sm font-medium">{{ prevChapter.title }}</span>
        </NuxtLink>
        <div v-else />

        <NuxtLink
          v-if="nextChapter"
          :to="`/collections/${workId}/chapters/${nextChapter.id}`"
          class="flex flex-col items-end rounded-xl border p-3.5 text-right transition hover:opacity-80"
          :style="{ borderColor: 'var(--r-border)', backgroundColor: 'var(--r-card)' }"
        >
          <span class="text-[11px]" :style="{ color: 'var(--r-muted)' }">下一章</span>
          <span class="mt-1 line-clamp-1 text-sm font-medium">{{ nextChapter.title }}</span>
        </NuxtLink>
        <div
          v-else
          class="flex flex-col items-end justify-center rounded-xl border border-dashed p-3.5 text-right text-xs"
          :style="{ borderColor: 'var(--r-border)', color: 'var(--r-muted)' }"
        >
          已是最新章节
        </div>
      </div>

      <!-- Inline Comments Preview Block at Article Bottom -->
      <section
        class="mt-14 border-t pt-8 font-sans"
        :style="{ borderColor: 'var(--r-border)' }"
        @click.stop
      >
        <h2 class="mb-4 text-base font-semibold">读者评论</h2>
        <CommentSection :work-id="workId" :chapter-id="chapterId" :work-author-id="author.id" />
      </section>
    </article>

    <!-- Floating Bottom Bar (Mobile-First One-Handed Controls) -->
    <nav
      class="fixed inset-x-0 bottom-0 z-40 border-t backdrop-blur-md transition-transform duration-200 pb-safe"
      :class="barsVisible ? 'translate-y-0' : 'translate-y-full'"
      :style="{ backgroundColor: 'var(--r-surface)', borderColor: 'var(--r-border)' }"
    >
      <div class="mx-auto flex max-w-3xl items-center justify-around px-2 pt-2">
        <button
          v-if="workType === 'collection'"
          class="flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] opacity-80 hover:opacity-100"
          @click="openPanel('toc')"
        >
          <List class="h-4 w-4" />
          <span>目录</span>
        </button>

        <button
          class="flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] opacity-80 hover:opacity-100"
          @click="openPanel('settings')"
        >
          <SlidersHorizontal class="h-4 w-4" />
          <span>排版</span>
        </button>

        <button
          class="flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] opacity-80 hover:opacity-100"
          @click="openPanel('comments')"
        >
          <MessageSquare class="h-4 w-4" />
          <span>评论</span>
        </button>

        <NuxtLink
          v-if="workType === 'collection' && nextChapter"
          :to="`/collections/${workId}/chapters/${nextChapter.id}`"
          class="flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] font-medium"
          :style="{ color: 'var(--r-accent)' }"
        >
          <ChevronRight class="h-4 w-4" />
          <span>下一章</span>
        </NuxtLink>
        <button
          v-else
          class="flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] opacity-80 hover:opacity-100"
          @click="toggleDarkQuick"
        >
          <Moon v-if="settings.theme !== 'dark'" class="h-4 w-4" />
          <Sun v-else class="h-4 w-4" />
          <span>{{ settings.theme === 'dark' ? '日间' : '夜间' }}</span>
        </button>
      </div>
    </nav>

    <!-- Slide-up Bottom Sheet Overlay -->
    <div v-if="activePanel" class="fixed inset-0 z-50 flex items-end justify-center font-sans">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-[1px]" @click="activePanel = null" />

      <!-- Reading Settings Sheet -->
      <div
        v-if="activePanel === 'settings'"
        class="relative z-10 w-full max-w-2xl rounded-t-2xl border-t p-5 shadow-2xl pb-safe"
        :style="{ backgroundColor: 'var(--r-card)', borderColor: 'var(--r-border)' }"
      >
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-sm font-semibold">阅读排版</h3>
          <button class="rounded-lg p-1 opacity-60 hover:opacity-100" aria-label="关闭阅读排版" @click="activePanel = null">
            <X class="h-4 w-4" />
          </button>
        </div>

        <div class="space-y-4 text-sm">
          <!-- Theme swatches -->
          <div>
            <div class="mb-2 text-xs" :style="{ color: 'var(--r-muted)' }">阅读主题</div>
            <div class="grid grid-cols-4 gap-2">
              <button
                v-for="th in themes"
                :key="th.id"
                class="flex items-center justify-center gap-1.5 rounded-xl border py-2.5 text-xs font-medium transition"
                :style="{
                  backgroundColor: th.bg,
                  color: th.fg,
                  borderColor: settings.theme === th.id ? 'var(--r-accent)' : th.border,
                  boxShadow: settings.theme === th.id ? '0 0 0 1px var(--r-accent)' : 'none',
                }"
                @click="update({ theme: th.id })"
              >
                {{ th.label }}
              </button>
            </div>
          </div>

          <!-- Font Size -->
          <div class="flex items-center justify-between">
            <span class="text-xs" :style="{ color: 'var(--r-muted)' }">字号（{{ settings.fontSize }}px）</span>
            <div class="flex items-center gap-2">
              <button
                class="rounded-lg border px-4 py-1.5 text-xs"
                :style="{ borderColor: 'var(--r-border)' }"
                @click="update({ fontSize: Math.max(14, settings.fontSize - 1) })"
              >
                A-
              </button>
              <button
                class="rounded-lg border px-4 py-1.5 text-xs"
                :style="{ borderColor: 'var(--r-border)' }"
                @click="update({ fontSize: Math.min(26, settings.fontSize + 1) })"
              >
                A+
              </button>
            </div>
          </div>

          <!-- Line height -->
          <div class="flex items-center justify-between">
            <span class="text-xs" :style="{ color: 'var(--r-muted)' }">行距</span>
            <div class="flex items-center gap-2">
              <button
                v-for="lh in [
                  { label: '紧凑', val: 1.65 },
                  { label: '舒适', val: 1.9 },
                  { label: '宽松', val: 2.15 },
                ]"
                :key="lh.val"
                class="rounded-lg border px-3 py-1.5 text-xs"
                :style="{
                  borderColor: settings.lineHeight === lh.val ? 'var(--r-accent)' : 'var(--r-border)',
                  color: settings.lineHeight === lh.val ? 'var(--r-accent)' : 'inherit',
                }"
                @click="update({ lineHeight: lh.val })"
              >
                {{ lh.label }}
              </button>
            </div>
          </div>

          <!-- Font Family & Paragraph Indent -->
          <div class="flex items-center justify-between">
            <span class="text-xs" :style="{ color: 'var(--r-muted)' }">字体与缩进</span>
            <div class="flex items-center gap-2">
              <button
                class="rounded-lg border px-3 py-1.5 text-xs"
                :style="{
                  borderColor: settings.fontFamily === 'serif' ? 'var(--r-accent)' : 'var(--r-border)',
                }"
                @click="update({ fontFamily: 'serif' })"
              >
                宋体
              </button>
              <button
                class="rounded-lg border px-3 py-1.5 text-xs"
                :style="{
                  borderColor: settings.fontFamily === 'sans' ? 'var(--r-accent)' : 'var(--r-border)',
                }"
                @click="update({ fontFamily: 'sans' })"
              >
                黑体
              </button>
              <button
                class="rounded-lg border px-3 py-1.5 text-xs"
                :style="{
                  borderColor: settings.paragraphIndent ? 'var(--r-accent)' : 'var(--r-border)',
                }"
                @click="update({ paragraphIndent: !settings.paragraphIndent })"
              >
                首行缩进
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- TOC Sheet (for Collections) -->
      <div
        v-else-if="activePanel === 'toc'"
        class="relative z-10 flex max-h-[75dvh] w-full max-w-2xl flex-col rounded-t-2xl border-t shadow-2xl pb-safe"
        :style="{ backgroundColor: 'var(--r-card)', borderColor: 'var(--r-border)' }"
      >
        <div class="flex items-center justify-between border-b px-5 py-3.5" :style="{ borderColor: 'var(--r-border)' }">
          <h3 class="text-sm font-semibold">目录（共 {{ chapters.length }} 篇）</h3>
          <button class="rounded-lg p-1 opacity-60 hover:opacity-100" aria-label="关闭目录" @click="activePanel = null">
            <X class="h-4 w-4" />
          </button>
        </div>
        <div class="flex-1 overflow-y-auto px-3 py-2">
          <NuxtLink
            v-for="(ch, idx) in chapters"
            :key="ch.id"
            :to="`/collections/${workId}/chapters/${ch.id}`"
            class="flex items-center justify-between rounded-xl px-3.5 py-3 text-sm transition hover:bg-black/5"
            :style="ch.id === chapterId ? { color: 'var(--r-accent)', fontWeight: 600 } : {}"
            @click="activePanel = null"
          >
            <span class="truncate">{{ idx + 1 }}. {{ ch.title }}</span>
            <span class="ml-3 shrink-0 text-xs opacity-50">{{ formatWords(ch.word_count) }}</span>
          </NuxtLink>
        </div>
      </div>

      <!-- Comments Sheet -->
      <div
        v-else-if="activePanel === 'comments'"
        class="relative z-10 flex max-h-[80dvh] w-full max-w-2xl flex-col rounded-t-2xl border-t shadow-2xl pb-safe"
        :style="{ backgroundColor: 'var(--r-card)', borderColor: 'var(--r-border)' }"
      >
        <div class="flex items-center justify-between border-b px-5 py-3.5" :style="{ borderColor: 'var(--r-border)' }">
          <h3 class="text-sm font-semibold">读者评论</h3>
          <button class="rounded-lg p-1 opacity-60 hover:opacity-100" aria-label="关闭评论" @click="activePanel = null">
            <X class="h-4 w-4" />
          </button>
        </div>
        <div class="flex-1 overflow-y-auto p-5">
          <CommentSection :work-id="workId" :chapter-id="chapterId" :work-author-id="author.id" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  ArrowLeft,
  Bookmark,
  ChevronRight,
  Heart,
  Home,
  List,
  MessageSquare,
  Moon,
  SlidersHorizontal,
  Sun,
  Type,
  X,
} from 'lucide-vue-next'
import type { ChapterSummary, UserBrief, WorkType } from '~/types'
import type { ReaderTheme } from '~/composables/useReaderSettings'

const props = defineProps<{
  workId: number
  workType: WorkType
  title: string
  subtitle?: string | null
  backTo: string
  backLabel: string
  author: UserBrief
  wordCount: number
  publishedAt?: string | null
  contentHtml: string
  chapterId?: number | null
  chapters?: ChapterSummary[]
  prevChapter?: ChapterSummary | null
  nextChapter?: ChapterSummary | null
  initialBookmarked?: boolean
  viewCount?: number
  initialLikeCount?: number
  initialLiked?: boolean
}>()

const router = useRouter()
const { isLoggedIn } = useAuth()
const { request } = useApi()
const toast = useToast()
const { settings, load, update, saveLocalProgress } = useReaderSettings()

const barsVisible = ref(true)
const activePanel = ref<'settings' | 'toc' | 'comments' | null>(null)
const scrollRatio = ref(0)
const bookmarked = ref(Boolean(props.initialBookmarked))
const localViewCount = ref(Number(props.viewCount || 0))
const likeCount = ref(Number(props.initialLikeCount || 0))
const liked = ref(Boolean(props.initialLiked))
const liking = ref(false)
const prefetchedNext = ref(false)

const GUEST_LIKES_KEY = 'sujian_liked_works_v1'

function readGuestLikes(): number[] {
  if (!import.meta.client) return []
  try {
    return JSON.parse(localStorage.getItem(GUEST_LIKES_KEY) || '[]')
  } catch {
    return []
  }
}

function writeGuestLikes(ids: number[]) {
  if (!import.meta.client) return
  try {
    localStorage.setItem(GUEST_LIKES_KEY, JSON.stringify(ids))
  } catch {
    // ignore
  }
}

async function toggleLike() {
  if (liking.value) return
  liking.value = true
  try {
    const action = liked.value ? 'unlike' : 'like'
    const res = await request<{ liked: boolean; like_count: number }>(`/public/works/${props.workId}/like`, {
      method: 'POST',
      body: { action },
    })
    liked.value = res.liked
    likeCount.value = res.like_count
    if (!isLoggedIn.value) {
      const cur = new Set(readGuestLikes())
      if (res.liked) cur.add(props.workId)
      else cur.delete(props.workId)
      writeGuestLikes([...cur])
    }
  } catch {
    toast.error('点赞失败，请稍后重试')
  } finally {
    liking.value = false
  }
}

const themes: Array<{ id: ReaderTheme; label: string; bg: string; fg: string; border: string }> = [
  { id: 'paper', label: '素纸', bg: '#faf8f5', fg: '#1f1c18', border: '#e7e1d7' },
  { id: 'sepia', label: '羊皮纸', bg: '#f3ead8', fg: '#382b1e', border: '#dfd1b8' },
  { id: 'sage', label: '青岚', bg: '#e7f0e6', fg: '#1f2e21', border: '#cde0cb' },
  { id: 'dark', label: '夜墨', bg: '#141413', fg: '#d6d3cd', border: '#2c2a27' },
]

const chapters = computed(() => props.chapters || [])

function goBack() {
  router.push(props.backTo)
}

function openPanel(panel: 'settings' | 'toc' | 'comments') {
  activePanel.value = activePanel.value === panel ? null : panel
}

function toggleDarkQuick() {
  update({ theme: settings.value.theme === 'dark' ? 'paper' : 'dark' })
}

function handleContentTap(e: MouseEvent) {
  const selection = window.getSelection()
  if (selection && selection.toString().length > 0) return
  if ((e.target as HTMLElement)?.closest('a,button')) return
  barsVisible.value = !barsVisible.value
}

async function toggleBookmark() {
  if (!isLoggedIn.value) {
    toast.info('登录后可将作品同步至云端书架')
    return
  }
  try {
    if (bookmarked.value) {
      await request(`/bookmarks/${props.workId}`, { method: 'DELETE' })
      bookmarked.value = false
      toast.success('已移出书架')
    } else {
      await request(`/bookmarks/${props.workId}`, {
        method: 'PUT',
        body: {
          last_chapter_id: props.chapterId || null,
          scroll_ratio: scrollRatio.value,
        },
      })
      bookmarked.value = true
      toast.success('已加入书架')
    }
  } catch {
    toast.error('操作失败')
  }
}

let lastScrollY = 0
let saveTimer: ReturnType<typeof setTimeout> | null = null

function onScroll() {
  const docH = document.documentElement.scrollHeight - window.innerHeight
  const curY = window.scrollY
  scrollRatio.value = docH > 0 ? Math.min(1, Math.max(0, curY / docH)) : 0

  // Auto-hide chrome when scrolling down on mobile for distraction-free reading
  if (curY > 80 && curY > lastScrollY + 18) {
    barsVisible.value = false
  } else if (curY < 40) {
    barsVisible.value = true
  }
  lastScrollY = curY

  // Silently prefetch next chapter when scrolling past 70%
  if (!prefetchedNext.value && scrollRatio.value > 0.7 && props.nextChapter) {
    prefetchedNext.value = true
    $fetch(`/api/v1/public/collections/${props.workId}/chapters/${props.nextChapter.id}`).catch(() => {})
  }

  // Debounced reading progress persistence
  if (saveTimer) clearTimeout(saveTimer)
  saveTimer = setTimeout(() => {
    saveLocalProgress(props.workId, {
      chapterId: props.chapterId || undefined,
      scrollRatio: scrollRatio.value,
    })
    if (isLoggedIn.value && bookmarked.value) {
      request(`/bookmarks/${props.workId}`, {
        method: 'PUT',
        body: {
          last_chapter_id: props.chapterId || null,
          scroll_ratio: scrollRatio.value,
        },
      }).catch(() => {})
    }
  }, 1500)
}

onMounted(() => {
  load()
  if (!isLoggedIn.value && readGuestLikes().includes(props.workId)) {
    liked.value = true
  }
  window.addEventListener('scroll', onScroll, { passive: true })
  request(`/public/works/${props.workId}/view`, { method: 'POST' })
    .then(() => {
      localViewCount.value += 1
    })
    .catch(() => {})
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
  if (saveTimer) clearTimeout(saveTimer)
})
</script>
