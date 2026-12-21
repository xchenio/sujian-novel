<template>
  <div class="space-y-6">
    <header class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">{{ collectionLabel }}</h1>
        <p v-if="collectionDescription" class="mt-1 text-sm text-ink-500">{{ collectionDescription }}</p>
      </div>

      <div class="flex items-center gap-2 text-xs">
        <button
          class="rounded-lg border px-3 py-1.5 transition"
          :class="sort === 'latest' ? 'border-ink-900 bg-ink-900 text-paper-50' : 'border-paper-300 bg-white text-ink-600'"
          @click="setFilter({ sort: 'latest', page: 1 })"
        >
          最近更新
        </button>
        <button
          class="rounded-lg border px-3 py-1.5 transition"
          :class="sort === 'popular' ? 'border-ink-900 bg-ink-900 text-paper-50' : 'border-paper-300 bg-white text-ink-600'"
          @click="setFilter({ sort: 'popular', page: 1 })"
        >
          热门阅读
        </button>
      </div>
    </header>

    <div class="space-y-3 rounded-2xl border border-paper-300/70 bg-white p-4">
      <form class="flex gap-2" @submit.prevent="setFilter({ q: keyword.trim() || undefined, page: 1 })">
        <input
          v-model="keyword"
          type="search"
          placeholder="搜索作品集名称或简介..."
          class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
        />
        <button class="shrink-0 rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700">
          筛选
        </button>
      </form>

      <div v-if="collectionCategories.length" class="no-scrollbar flex items-center gap-1.5 overflow-x-auto">
        <button
          class="shrink-0 rounded-full px-3 py-1 text-xs transition"
          :class="!category ? 'bg-ink-900 text-paper-50' : 'bg-paper-200/80 text-ink-600 hover:bg-paper-300'"
          @click="setFilter({ category: undefined, page: 1 })"
        >
          全部{{ collectionLabel }}分类
        </button>
        <button
          v-for="cat in collectionCategories"
          :key="cat.id"
          class="shrink-0 rounded-full px-3 py-1 text-xs transition"
          :class="category === cat.slug ? 'bg-ink-900 text-paper-50' : 'bg-paper-200/80 text-ink-600 hover:bg-paper-300'"
          @click="setFilter({ category: cat.slug, page: 1 })"
        >
          {{ cat.name }}
        </button>
      </div>
    </div>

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
      暂无符合条件的作品集
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Category, Tag, WorkCard as WorkCardType } from '~/types'

const route = useRoute()
const router = useRouter()
const { siteInfo, collectionLabel, collectionDescription } = useSiteConfig()
const pageSize = computed(() => Math.max(1, Number(siteInfo.value.home_page_size || 10)))

const category = computed(() => (route.query.category as string) || '')
const tag = computed(() => (route.query.tag as string) || '')
const q = computed(() => (route.query.q as string) || '')
const sort = computed(() => ((route.query.sort as string) === 'popular' ? 'popular' : 'latest'))
const page = computed(() => Math.max(1, Number(route.query.page || 1)))
const keyword = ref(q.value)

const { data: taxonomy } = await useFetch<{ categories: Category[]; tags: Tag[] }>('/api/v1/public/taxonomy')
const collectionCategories = computed(() =>
  (taxonomy.value?.categories || []).filter((c) => c.scope === 'collection' || c.scope === 'both'),
)

const queryParams = computed(() => {
  const params: Record<string, any> = {
    work_type: 'collection',
    sort: sort.value,
    page: page.value,
    page_size: pageSize.value,
  }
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
  const label = collectionLabel.value
  return {
    title: `${label} · ${siteName}`,
    description: collectionDescription.value || `浏览 ${siteName} 全部${label}。`,
    type: 'website',
    path: '/collections',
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
