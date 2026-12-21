<template>
  <div class="space-y-6">
    <header class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">
          {{ isAllMode ? '全部作品' : singleLabel }}
        </h1>
        <p v-if="isAllMode || singleDescription" class="mt-1 text-sm text-ink-500">
          {{ isAllMode ? `按关键词或标签浏览全站已发布${singleLabel}与${collectionLabel}` : singleDescription }}
        </p>
      </div>

      <div class="flex items-center gap-2 text-xs">
        <button
          class="rounded-lg border px-3 py-1.5 transition"
          :class="sort === 'latest' ? 'border-ink-900 bg-ink-900 text-paper-50' : 'border-paper-300 bg-white text-ink-600'"
          @click="setFilter({ sort: 'latest', page: 1 })"
        >
          最新
        </button>
        <button
          class="rounded-lg border px-3 py-1.5 transition"
          :class="sort === 'popular' ? 'border-ink-900 bg-ink-900 text-paper-50' : 'border-paper-300 bg-white text-ink-600'"
          @click="setFilter({ sort: 'popular', page: 1 })"
        >
          热门
        </button>
      </div>
    </header>

    <!-- Filters Bar -->
    <div class="space-y-3 rounded-2xl border border-paper-300/70 bg-white p-4">
      <form class="flex gap-2" @submit.prevent="setFilter({ q: keyword.trim() || undefined, page: 1 })">
        <input
          v-model="keyword"
          type="search"
          placeholder="搜索标题或简介..."
          class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
        />
        <button class="shrink-0 rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700">
          筛选
        </button>
      </form>

      <!-- Categories -->
      <div v-if="filteredCategories.length" class="no-scrollbar flex items-center gap-1.5 overflow-x-auto">
        <button
          class="shrink-0 rounded-full px-3 py-1 text-xs transition"
          :class="!category ? 'bg-ink-900 text-paper-50' : 'bg-paper-200/80 text-ink-600 hover:bg-paper-300'"
          @click="setFilter({ category: undefined, page: 1 })"
        >
          全部分类
        </button>
        <button
          v-for="cat in filteredCategories"
          :key="cat.id"
          class="shrink-0 rounded-full px-3 py-1 text-xs transition"
          :class="category === cat.slug ? 'bg-ink-900 text-paper-50' : 'bg-paper-200/80 text-ink-600 hover:bg-paper-300'"
          @click="setFilter({ category: cat.slug, page: 1 })"
        >
          {{ cat.name }}
        </button>
      </div>

      <!-- Active tag filter chip -->
      <div v-if="tag || q" class="flex flex-wrap items-center gap-2 text-xs">
        <span class="text-ink-400">当前筛选：</span>
        <span v-if="tag" class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-amber-800">
          标签: {{ tag }}
          <button @click="setFilter({ tag: undefined, page: 1 })">×</button>
        </span>
        <span v-if="q" class="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-0.5 text-stone-700">
          关键词: {{ q }}
          <button @click="keyword = ''; setFilter({ q: undefined, page: 1 })">×</button>
        </span>
      </div>
    </div>

    <!-- Works List -->
    <div v-if="pending" class="py-12 text-center text-sm text-ink-400">加载中...</div>
    <div v-else-if="data?.items?.length" class="space-y-3.5">
      <WorkCard v-for="w in data.items" :key="w.id" :work="w" />

      <NumberPagination
        :page="page"
        :page-size="pageSize"
        :total="data.total"
        @change="(p) => setFilter({ page: p })"
      />
    </div>
    <div v-else class="rounded-2xl border border-dashed border-paper-300 bg-white/60 py-14 text-center text-sm text-ink-400">
      没有找到符合条件的作品
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Category, Tag, WorkCard as WorkCardType } from '~/types'

const route = useRoute()
const router = useRouter()
const { siteInfo, singleLabel, collectionLabel, singleDescription } = useSiteConfig()
const pageSize = computed(() => Math.max(1, Number(siteInfo.value.home_page_size || 10)))

const isAllMode = computed(() => route.query.all === '1')
const category = computed(() => (route.query.category as string) || '')
const tag = computed(() => (route.query.tag as string) || '')
const q = computed(() => (route.query.q as string) || '')
const sort = computed(() => ((route.query.sort as string) === 'popular' ? 'popular' : 'latest'))
const page = computed(() => Math.max(1, Number(route.query.page || 1)))

const keyword = ref(q.value)
watch(q, (v) => {
  keyword.value = v
})

const { data: taxonomy } = await useFetch<{ categories: Category[]; tags: Tag[] }>('/api/v1/public/taxonomy')
const filteredCategories = computed(() =>
  (taxonomy.value?.categories || []).filter((c) => isAllMode.value || c.scope === 'single' || c.scope === 'both'),
)

const queryParams = computed(() => {
  const params: Record<string, any> = {
    sort: sort.value,
    page: page.value,
    page_size: pageSize.value,
  }
  if (!isAllMode.value) params.work_type = 'single'
  if (category.value) params.category = category.value
  if (tag.value) params.tag = tag.value
  if (q.value) params.q = q.value
  return params
})

const { data, pending } = await useFetch<{ items: WorkCardType[]; total: number; page: number; page_size: number }>(
  '/api/v1/public/works',
  { query: queryParams, watch: [queryParams] },
)

const totalPages = computed(() => Math.max(1, Math.ceil((data.value?.total || 0) / pageSize.value)))

function setFilter(patch: Record<string, any>) {
  const next = { ...route.query, ...patch }
  Object.keys(next).forEach((k) => {
    if (next[k] === undefined || next[k] === '') delete next[k]
  })
  router.push({ query: next })
}

usePageSeo(() => {
  const siteName = siteInfo.value.site_name || '素笺文学'
  const label = isAllMode.value ? '全部作品' : singleLabel.value
  return {
    title: `${label} · ${siteName}`,
    description: isAllMode.value
      ? `浏览 ${siteName} 全部作品，支持按分类与关键词快速发现好文字。`
      : singleDescription.value || `浏览 ${siteName} 精选${label}。`,
    type: 'website',
    path: '/singles',
    noindex: Boolean(q.value),
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'CollectionPage',
      name: `${label} · ${siteName}`,
      inLanguage: 'zh-CN',
    },
  }
})
</script>
