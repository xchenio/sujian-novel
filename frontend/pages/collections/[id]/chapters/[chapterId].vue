<template>
  <div v-if="chapter">
    <ReaderImmersiveReader
      :work-id="chapter.work_id"
      work-type="collection"
      :title="chapter.title"
      :subtitle="chapter.work_title"
      :back-to="`/collections/${chapter.work_id}`"
      :back-label="chapter.work_title"
      :author="chapter.author"
      :word-count="chapter.word_count"
      :published-at="chapter.published_at"
      :content-html="chapter.content_html"
      :chapter-id="chapter.id"
      :chapters="workDetail?.chapters || []"
      :prev-chapter="chapter.prev_chapter"
      :next-chapter="chapter.next_chapter"
      :initial-bookmarked="workDetail?.bookmarked"
      :view-count="workDetail?.view_count || 0"
      :initial-like-count="workDetail?.like_count || 0"
      :initial-liked="workDetail?.liked || false"
    />
  </div>
  <div v-else class="flex min-h-dvh flex-col items-center justify-center bg-paper-100 p-6 text-center">
    <p class="text-sm text-ink-500">章节不存在或尚未发布</p>
    <NuxtLink :to="`/collections/${route.params.id}`" class="mt-4 rounded-xl bg-ink-900 px-4 py-2 text-xs text-paper-50">
      返回目录
    </NuxtLink>
  </div>
</template>

<script setup lang="ts">
import type { ChapterRead, WorkDetailPublic } from '~/types'

definePageMeta({ layout: 'reader' })

const route = useRoute()
const { siteInfo } = useSiteConfig()
const headers = import.meta.server ? useRequestHeaders(['cookie']) : undefined

const [{ data: chapter }, { data: workDetail }] = await Promise.all([
  useFetch<ChapterRead>(
    () => `/api/v1/public/collections/${route.params.id}/chapters/${route.params.chapterId}`,
    { headers },
  ),
  useFetch<WorkDetailPublic>(() => `/api/v1/public/works/${route.params.id}`, { headers }),
])

usePageSeo(() => {
  const siteName = siteInfo.value.site_name || '素笺文学'
  const ch = chapter.value
  const w = workDetail.value
  if (!ch) {
    return { title: `章节阅读 · ${siteName}`, noindex: true }
  }
  const desc = (w?.summary || '').trim() || `阅读《${ch.work_title}》最新章节：${ch.title}，作者 ${ch.author.nickname}。`
  return {
    title: `${ch.title} - ${ch.work_title} · ${siteName}`,
    description: desc,
    image: w?.cover_url,
    type: 'article',
    path: `/collections/${ch.work_id}/chapters/${ch.id}`,
    publishedTime: ch.published_at,
    authorName: ch.author.nickname,
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'Chapter',
      name: ch.title,
      position: ch.sort_order,
      wordCount: ch.word_count,
      inLanguage: 'zh-CN',
      isPartOf: { '@type': 'Book', name: ch.work_title },
      author: { '@type': 'Person', name: ch.author.nickname },
      datePublished: ch.published_at,
    },
  }
})
</script>
