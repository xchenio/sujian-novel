<template>
  <div v-if="work" class="space-y-8">
    <!-- Collection Overview Card -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-7">
      <div class="flex flex-col gap-5 sm:flex-row">
        <div
          v-if="work.cover_url"
          class="h-44 w-32 shrink-0 self-center overflow-hidden rounded-xl border border-paper-200 bg-paper-200"
        >
          <SmartImg :src="work.cover_url" :alt="work.title" class="h-full w-full object-cover" />
        </div>

        <div class="flex flex-1 flex-col justify-between">
          <div>
            <div class="flex flex-wrap items-center gap-2 text-xs">
              <span class="rounded-full bg-amber-50 px-2.5 py-0.5 font-medium text-amber-800">{{ collectionLabel }}</span>
              <span v-if="work.category" class="rounded-full bg-paper-200 px-2.5 py-0.5 text-ink-700">
                {{ work.category.name }}
              </span>
              <span class="text-ink-400">
                {{ work.serial_status === 'completed' ? '已完结' : '连载中' }}
              </span>
            </div>

            <h1 class="mt-2.5 font-serif text-2xl font-semibold text-ink-900 sm:text-3xl">
              {{ work.title }}
            </h1>

            <div class="mt-2 flex flex-wrap items-center gap-2 text-xs text-ink-500">
              <NuxtLink :to="`/author/${work.author.id}`" class="font-medium text-ink-800 hover:underline">
                {{ work.author.nickname }}
              </NuxtLink>
              <span>·</span>
              <span>{{ formatWords(work.word_count) }}</span>
              <span>·</span>
              <span>共 {{ work.chapters.length }} 篇</span>
              <span>·</span>
              <span>{{ formatCount(viewCount) }} 浏览</span>
              <span>·</span>
              <span>{{ formatCount(likeCount) }} 点赞</span>
              <span>·</span>
              <span>{{ formatCount(work.comment_count || 0) }} 评论</span>
            </div>

            <p v-if="work.summary" class="mt-3.5 text-sm leading-relaxed text-ink-600">
              {{ work.summary }}
            </p>

            <div v-if="work.tags?.length" class="mt-3 flex flex-wrap gap-1.5">
              <NuxtLink
                v-for="t in work.tags"
                :key="t.id"
                :to="`/singles?all=1&tag=${t.slug}`"
                class="rounded-full bg-paper-200/80 px-2.5 py-0.5 text-xs text-ink-600 hover:bg-ink-900 hover:text-paper-50"
              >
                #{{ t.name }}
              </NuxtLink>
            </div>
          </div>

          <!-- Primary Reading Actions -->
          <div class="mt-5 flex flex-wrap items-center gap-2.5">
            <NuxtLink
              v-if="resumeChapterId"
              :to="`/collections/${work.id}/chapters/${resumeChapterId}`"
              class="rounded-xl bg-ink-900 px-5 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700"
            >
              {{ hasSavedProgress ? '继续阅读' : '开始阅读' }}
            </NuxtLink>
            <button
              class="rounded-xl border border-paper-300 bg-paper-50 px-4 py-2.5 text-sm font-medium text-ink-700 transition hover:border-ink-900"
              @click="toggleBookmark"
            >
              {{ bookmarked ? '已在书架' : '加入书架' }}
            </button>
            <button
              :disabled="liking"
              class="inline-flex items-center gap-1.5 rounded-xl border px-4 py-2.5 text-sm font-medium transition"
              :class="liked ? 'border-accent-600 bg-accent-600 text-white' : 'border-paper-300 bg-paper-50 text-ink-700 hover:border-ink-900'"
              @click="toggleLike"
            >
              <Heart class="h-4 w-4" :class="liked ? 'fill-current' : ''" />
              <span>{{ liked ? '已赞' : '点赞' }} {{ formatCount(likeCount) }}</span>
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- Chapter TOC -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
      <div class="mb-4 flex items-center justify-between">
        <h2 class="font-serif text-lg font-semibold text-ink-900">
          目录 <span class="ml-1 text-xs font-normal text-ink-400">({{ work.chapters.length }} 篇)</span>
        </h2>
        <button class="text-xs text-ink-500 hover:text-ink-900" @click="reversed = !reversed">
          {{ reversed ? '正序' : '倒序' }}
        </button>
      </div>

      <div v-if="orderedChapters.length" class="divide-y divide-paper-200">
        <NuxtLink
          v-for="ch in orderedChapters"
          :key="ch.id"
          :to="`/collections/${work.id}/chapters/${ch.id}`"
          class="flex items-center justify-between gap-3 py-3.5 text-sm transition hover:text-accent-600"
        >
          <span class="truncate font-medium text-ink-800">{{ ch.title }}</span>
          <div class="flex shrink-0 items-center gap-3 text-xs text-ink-400">
            <span>{{ formatWords(ch.word_count) }}</span>
            <span class="hidden sm:inline">{{ formatDate(ch.published_at) }}</span>
          </div>
        </NuxtLink>
      </div>
      <p v-else class="py-8 text-center text-sm text-ink-400">暂无已发布章节</p>
    </section>

    <!-- Collection Comments -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
      <h2 class="mb-4 font-serif text-lg font-semibold text-ink-900">作品集书评</h2>
      <CommentSection :work-id="work.id" :work-author-id="work.author.id" />
    </section>
  </div>

  <div v-else class="py-20 text-center text-sm text-ink-400">作品集不存在或尚未发布</div>
</template>

<script setup lang="ts">
import { Heart } from 'lucide-vue-next'
import type { WorkDetailPublic } from '~/types'

const route = useRoute()
const { siteInfo, collectionLabel } = useSiteConfig()
const { isLoggedIn } = useAuth()
const { request } = useApi()
const toast = useToast()
const { getLocalProgress } = useReaderSettings()

const headers = import.meta.server ? useRequestHeaders(['cookie']) : undefined
const { data: work } = await useFetch<WorkDetailPublic>(`/api/v1/public/works/${route.params.id}`, {
  headers,
})

const reversed = ref(false)
const bookmarked = ref(Boolean(work.value?.bookmarked))
const viewCount = ref(Number(work.value?.view_count || 0))
const likeCount = ref(Number(work.value?.like_count || 0))
const liked = ref(Boolean(work.value?.liked))
const liking = ref(false)
const localChapterId = ref<number | undefined>(undefined)

const GUEST_LIKES_KEY = 'sujian_liked_works_v1'

onMounted(() => {
  if (work.value) {
    const p = getLocalProgress(work.value.id)
    if (p?.chapterId) localChapterId.value = p.chapterId
    if (!isLoggedIn.value) {
      try {
        const ids: number[] = JSON.parse(localStorage.getItem(GUEST_LIKES_KEY) || '[]')
        if (ids.includes(work.value.id)) liked.value = true
      } catch {
        // ignore
      }
    }
    request(`/public/works/${work.value.id}/view`, { method: 'POST' })
      .then(() => {
        viewCount.value += 1
      })
      .catch(() => {})
  }
})

async function toggleLike() {
  if (!work.value || liking.value) return
  liking.value = true
  try {
    const res = await request<{ liked: boolean; like_count: number }>(`/public/works/${work.value.id}/like`, {
      method: 'POST',
      body: { action: liked.value ? 'unlike' : 'like' },
    })
    liked.value = res.liked
    likeCount.value = res.like_count
    if (!isLoggedIn.value) {
      try {
        const ids = new Set<number>(JSON.parse(localStorage.getItem(GUEST_LIKES_KEY) || '[]'))
        if (res.liked) ids.add(work.value.id)
        else ids.delete(work.value.id)
        localStorage.setItem(GUEST_LIKES_KEY, JSON.stringify([...ids]))
      } catch {
        // ignore
      }
    }
  } catch {
    toast.error('点赞失败')
  } finally {
    liking.value = false
  }
}

const orderedChapters = computed(() => {
  const list = work.value?.chapters || []
  return reversed.value ? [...list].reverse() : list
})

const hasSavedProgress = computed(() =>
  Boolean(work.value?.last_chapter_id || localChapterId.value),
)

const resumeChapterId = computed(() => {
  const list = work.value?.chapters || []
  if (!list.length) return null
  const saved = work.value?.last_chapter_id || localChapterId.value
  if (saved && list.some((c) => c.id === saved)) return saved
  return list[0].id
})

async function toggleBookmark() {
  if (!work.value) return
  if (!isLoggedIn.value) {
    toast.info('请先登录后再加入云端书架')
    return
  }
  try {
    if (bookmarked.value) {
      await request(`/bookmarks/${work.value.id}`, { method: 'DELETE' })
      bookmarked.value = false
      toast.success('已移出书架')
    } else {
      await request(`/bookmarks/${work.value.id}`, {
        method: 'PUT',
        body: { last_chapter_id: resumeChapterId.value, scroll_ratio: 0 },
      })
      bookmarked.value = true
      toast.success('已加入书架')
    }
  } catch {
    toast.error('操作失败')
  }
}

usePageSeo(() => {
  const siteName = siteInfo.value.site_name || '素笺文学'
  const w = work.value
  if (!w) {
    return { title: `${collectionLabel.value}详情 · ${siteName}`, noindex: true }
  }
  const desc = (w.summary || '').trim() || `${w.author.nickname} 创作的${collectionLabel.value}《${w.title}》，共 ${w.chapters.length} 篇。`
  const kw = [w.category?.name, ...(w.tags || []).map((t) => t.name)].filter(Boolean).join(',')
  return {
    title: `${w.title} · ${siteName}`,
    description: desc,
    keywords: kw || undefined,
    image: w.cover_url,
    type: 'book',
    path: `/collections/${w.id}`,
    publishedTime: w.published_at || w.created_at,
    modifiedTime: w.last_chapter_at || w.updated_at,
    authorName: w.author.nickname,
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'Book',
      name: w.title,
      description: desc,
      inLanguage: 'zh-CN',
      author: { '@type': 'Person', name: w.author.nickname },
      datePublished: w.published_at || w.created_at,
      dateModified: w.last_chapter_at || w.updated_at,
      publisher: { '@type': 'Organization', name: siteName },
    },
  }
})
</script>
