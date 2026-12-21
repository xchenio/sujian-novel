<template>
  <div v-if="work">
    <ReaderImmersiveReader
      :work-id="work.id"
      work-type="single"
      :title="work.title"
      :subtitle="work.category ? `${singleLabel} · ${work.category.name}` : singleLabel"
      back-to="/singles"
      :back-label="`返回${singleLabel}`"
      :author="work.author"
      :word-count="work.word_count"
      :published-at="work.published_at"
      :content-html="work.content_html || ''"
      :initial-bookmarked="work.bookmarked"
      :view-count="work.view_count"
      :initial-like-count="work.like_count"
      :initial-liked="work.liked"
    />
  </div>
  <div v-else class="flex min-h-dvh flex-col items-center justify-center bg-paper-100 p-6 text-center">
    <p class="text-sm text-ink-500">文章不存在或尚未发布</p>
    <NuxtLink to="/" class="mt-4 rounded-xl bg-ink-900 px-4 py-2 text-xs text-paper-50">返回首页</NuxtLink>
  </div>
</template>

<script setup lang="ts">
import type { WorkDetailPublic } from '~/types'

definePageMeta({ layout: 'reader' })

const route = useRoute()
const { siteInfo, singleLabel } = useSiteConfig()
const headers = import.meta.server ? useRequestHeaders(['cookie']) : undefined
const { data: work } = await useFetch<WorkDetailPublic>(`/api/v1/public/works/${route.params.id}`, {
  headers,
})

usePageSeo(() => {
  const siteName = siteInfo.value.site_name || '素笺文学'
  const w = work.value
  if (!w) {
    return { title: `${singleLabel.value}阅读 · ${siteName}`, noindex: true }
  }
  const desc = (w.summary || w.excerpt || '').trim() || `${w.author.nickname} 创作的${singleLabel.value}《${w.title}》`
  const kw = [w.category?.name, ...(w.tags || []).map((t) => t.name)].filter(Boolean).join(',')
  return {
    title: `${w.title} · ${siteName}`,
    description: desc,
    keywords: kw || undefined,
    image: w.cover_url,
    type: 'article',
    path: `/singles/${w.id}`,
    publishedTime: w.published_at || w.created_at,
    modifiedTime: w.updated_at,
    authorName: w.author.nickname,
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'Article',
      headline: w.title,
      description: desc,
      inLanguage: 'zh-CN',
      wordCount: w.word_count,
      datePublished: w.published_at || w.created_at,
      dateModified: w.updated_at,
      author: { '@type': 'Person', name: w.author.nickname },
      publisher: { '@type': 'Organization', name: siteName },
    },
  }
})
</script>
