<template>
  <div class="space-y-8 sm:space-y-10">
    <!-- Quiet Minimalist Editorial Header -->
    <section class="rounded-2xl border border-paper-300/70 bg-white px-5 py-6 sm:px-8 sm:py-8">
      <div>
        <p
          v-if="heroEyebrow"
          class="text-xs font-medium uppercase tracking-[0.2em] text-ink-400"
        >
          {{ heroEyebrow }}
        </p>
        <h1
          class="font-serif text-2xl font-semibold tracking-tight text-ink-900 sm:text-3xl"
          :class="heroEyebrow ? 'mt-1.5' : ''"
        >
          {{ heroTitle }}
        </h1>
        <p class="mt-2 text-sm leading-relaxed text-ink-500">
          {{ siteInfo.tagline || home?.site_info?.tagline || '安静阅读，自由写作' }}
          <span v-if="siteInfo.description || home?.site_info?.description" class="hidden sm:inline">
            —— {{ siteInfo.description || home?.site_info?.description }}
          </span>
        </p>
      </div>

      <!-- Optional Site Announcement -->
      <div
        v-if="home?.site_info?.announcement"
        class="mt-4 rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-2.5 text-xs leading-relaxed text-amber-900"
      >
        {{ home.site_info.announcement }}
      </div>
    </section>

    <!-- Featured Picks -->
    <section v-if="home?.featured_works?.length" class="space-y-3.5">
      <div class="flex items-center justify-between">
        <h2 class="font-serif text-lg font-semibold text-ink-900">编辑精选</h2>
      </div>
      <div class="grid gap-3.5 sm:grid-cols-2">
        <WorkCard v-for="w in home.featured_works" :key="w.id" :work="w" />
      </div>
    </section>

    <!-- Clean Switchable Content Feed: All / Singles / Collections -->
    <section id="home-feed" class="space-y-4 scroll-mt-20">
      <div class="flex items-center justify-between border-b border-paper-300/70 pb-3">
        <div class="flex items-center gap-1 rounded-xl bg-paper-200/80 p-1 text-xs font-medium sm:text-sm">
          <button
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="activeTab === 'all' ? 'bg-white text-ink-900 shadow-xs' : 'text-ink-500 hover:text-ink-900'"
            @click="switchTab('all')"
          >
            最新推荐
          </button>
          <button
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="activeTab === 'single' ? 'bg-white text-ink-900 shadow-xs' : 'text-ink-500 hover:text-ink-900'"
            @click="switchTab('single')"
          >
            {{ singleLabel }}
          </button>
          <button
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="activeTab === 'collection' ? 'bg-white text-ink-900 shadow-xs' : 'text-ink-500 hover:text-ink-900'"
            @click="switchTab('collection')"
          >
            {{ collectionLabel }}
          </button>
        </div>

        <NuxtLink
          :to="viewAllTarget"
          class="text-xs text-ink-500 transition hover:text-ink-900"
        >
          查看全部 →
        </NuxtLink>
      </div>

      <!-- Scoped Sub-Categories: Hidden on default "最新推荐", shown only on 单篇 / 文集 -->
      <div
        v-if="activeTab !== 'all' && scopedCategories.length"
        class="no-scrollbar scroll-fade-x flex items-center gap-2 overflow-x-auto pr-8 pb-0.5"
      >
        <button
          type="button"
          class="shrink-0 rounded-full border px-3.5 py-1 text-xs font-medium transition"
          :class="
            !activeCategory
              ? 'border-ink-900 bg-ink-900 text-paper-50'
              : 'border-paper-300 bg-white text-ink-600 hover:border-ink-900 hover:text-ink-900'
          "
          @click="selectCategory('')"
        >
          全部{{ activeTab === 'single' ? singleLabel : collectionLabel }}
        </button>
        <button
          v-for="cat in scopedCategories"
          :key="cat.id"
          type="button"
          class="shrink-0 rounded-full border px-3.5 py-1 text-xs font-medium transition"
          :class="
            activeCategory === cat.slug
              ? 'border-ink-900 bg-ink-900 text-paper-50'
              : 'border-paper-300 bg-white text-ink-600 hover:border-ink-900 hover:text-ink-900'
          "
          @click="selectCategory(cat.slug)"
        >
          {{ cat.name }}
        </button>
      </div>

      <div v-if="feedPending" class="py-12 text-center text-sm text-ink-400">加载中...</div>
      <div v-else-if="displayedWorks.length" class="space-y-3.5">
        <WorkCard v-for="w in displayedWorks" :key="w.id" :work="w" />

        <NumberPagination
          :page="currentPage"
          :page-size="homePageSize"
          :total="feedTotal"
          @change="changePage"
        />
      </div>
      <div
        v-else
        class="rounded-2xl border border-dashed border-paper-300 bg-white/60 py-14 text-center text-sm text-ink-400"
      >
        暂无已发布作品，欢迎登录后开启你的第一篇创作。
      </div>
    </section>

    <!-- Bottom Literary Site Chronicle Bento Widget (Toggleable in Admin Settings) -->
    <SiteChronicleWidget
      v-if="home?.features?.show_home_chronicle !== false && home?.site_stats"
      :stats="home.site_stats"
      :launch-date="siteInfo.launch_date || home.site_info?.launch_date"
      :presets="siteInfo.chronicle_presets?.length ? siteInfo.chronicle_presets : home.site_info?.chronicle_presets"
      :refresh-hours="siteInfo.quote_refresh_hours || home.site_info?.quote_refresh_hours || 1"
    />
  </div>
</template>

<script setup lang="ts">
import type { HomeData, WorkCard as WorkCardType } from '~/types'

const route = useRoute()
const router = useRouter()
const { data: home } = await useFetch<HomeData>('/api/v1/public/home')
const { siteInfo, singleLabel, collectionLabel } = useSiteConfig()

const heroEyebrow = computed(() => {
  const v = siteInfo.value.hero_eyebrow ?? home.value?.site_info?.hero_eyebrow
  return (v ?? 'MODERN LITERARY SPACE').trim()
})

const heroTitle = computed(() => {
  const custom = (siteInfo.value.hero_title || home.value?.site_info?.hero_title || '').trim()
  return custom || siteInfo.value.site_name || home.value?.site_info?.site_name || '素笺文学'
})

const activeTab = computed<'all' | 'single' | 'collection'>(() => {
  const t = route.query.tab as string
  return t === 'single' || t === 'collection' ? t : 'all'
})
const activeCategory = computed(() => (route.query.category as string) || '')
const viewAllTarget = computed(() => {
  if (activeTab.value === 'collection') {
    return activeCategory.value
      ? { path: '/collections', query: { category: activeCategory.value } }
      : '/collections'
  }
  if (activeTab.value === 'single') {
    return activeCategory.value
      ? { path: '/singles', query: { category: activeCategory.value } }
      : '/singles'
  }
  return { path: '/singles', query: { all: '1' } }
})
const currentPage = computed(() => Math.max(1, Number(route.query.page || 1)))
const homePageSize = computed(() =>
  Math.max(1, Number(siteInfo.value.home_page_size || home.value?.site_info?.home_page_size || 10)),
)

const scopedCategories = computed(() => {
  if (activeTab.value === 'all') return []
  return (home.value?.categories || []).filter(
    (c) => c.scope === 'both' || c.scope === activeTab.value,
  )
})

const feedQuery = computed(() => {
  const q: Record<string, any> = {
    sort: 'latest',
    page: currentPage.value,
    page_size: homePageSize.value,
  }
  if (activeTab.value !== 'all') {
    q.work_type = activeTab.value
    if (activeCategory.value) {
      q.category = activeCategory.value
    }
  }
  return q
})

const { data: feedData, pending: feedPending } = await useFetch<{
  items: WorkCardType[]
  total: number
  page: number
  page_size: number
}>('/api/v1/public/works', {
  query: feedQuery,
  watch: [feedQuery],
})

const displayedWorks = computed<WorkCardType[]>(() => feedData.value?.items || [])
const feedTotal = computed(() => Number(feedData.value?.total || 0))

function switchTab(tab: 'all' | 'single' | 'collection') {
  const next: Record<string, any> = { ...route.query }
  if (tab === 'all') delete next.tab
  else next.tab = tab
  delete next.category
  delete next.page
  router.push({ query: next })
}

function selectCategory(slug: string) {
  const next: Record<string, any> = { ...route.query }
  if (!slug) delete next.category
  else next.category = slug
  delete next.page
  router.push({ query: next })
}

function changePage(targetPage: number) {
  const next: Record<string, any> = { ...route.query }
  if (targetPage <= 1) delete next.page
  else next.page = String(targetPage)
  router.push({ query: next })
  if (import.meta.client) {
    nextTick(() => {
      document.getElementById('home-feed')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }
}

usePageSeo(() => {
  const name = siteInfo.value.site_name || home.value?.site_info?.site_name || '素笺文学'
  const tagline = siteInfo.value.tagline || home.value?.site_info?.tagline || '现代轻文学站'
  const desc = siteInfo.value.description || home.value?.site_info?.description || tagline
  return {
    title: `${name} · ${tagline}`,
    description: desc,
    type: 'website',
    path: '/',
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'WebSite',
      name,
      description: desc,
      inLanguage: 'zh-CN',
      potentialAction: {
        '@type': 'SearchAction',
        target: '/singles?all=1&q={search_term_string}',
        'query-input': 'required name=search_term_string',
      },
    },
  }
})
</script>
