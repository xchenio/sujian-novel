<template>
  <div v-if="data" class="space-y-6">
    <section class="rounded-2xl border border-paper-300/80 bg-white p-6">
      <div class="flex flex-wrap items-center gap-3">
        <div class="flex h-12 w-12 items-center justify-center rounded-full bg-ink-900 font-serif text-lg text-paper-50">
          {{ data.author.nickname.slice(0, 1) }}
        </div>
        <div>
          <div class="flex items-center gap-2">
            <h1 class="font-serif text-xl font-semibold text-ink-900">{{ data.author.nickname }}</h1>
            <span
              v-if="roleMeta(data.author.role)"
              class="rounded-full border px-2 py-0.5 text-[11px]"
              :class="roleMeta(data.author.role)?.color"
            >
              {{ roleMeta(data.author.role)?.label }}
            </span>
          </div>
          <p class="mt-1 text-sm text-ink-500">{{ data.author.bio || '这位作者还没有留下简介。' }}</p>
        </div>
      </div>
    </section>

    <section class="space-y-3.5">
      <h2 class="font-serif text-lg font-semibold text-ink-900">
        公开发表作品 <span class="text-xs font-normal text-ink-400">({{ data.works.length }})</span>
      </h2>
      <div v-if="data.works.length" class="space-y-3.5">
        <WorkCard v-for="w in data.works" :key="w.id" :work="w" />
      </div>
      <div v-else class="rounded-2xl border border-dashed border-paper-300 bg-white/60 py-12 text-center text-sm text-ink-400">
        暂无公开作品
      </div>
    </section>
  </div>
  <div v-else class="py-16 text-center text-sm text-ink-400">未找到该作者</div>
</template>

<script setup lang="ts">
import type { UserBrief, WorkCard as WorkCardType } from '~/types'

const route = useRoute()
const { roleMeta } = useAuth()
const { siteInfo } = useSiteConfig()
const { data } = await useFetch<{ author: UserBrief; works: WorkCardType[] }>(
  `/api/v1/public/authors/${route.params.id}`,
)

usePageSeo(() => {
  const siteName = siteInfo.value.site_name || '素笺文学'
  const a = data.value?.author
  if (!a) {
    return { title: `作者主页 · ${siteName}`, noindex: true }
  }
  const desc = (a.bio || '').trim() || `${a.nickname} 在 ${siteName} 公开了 ${data.value?.works.length || 0} 部文学作品。`
  return {
    title: `${a.nickname} 的作品集 · ${siteName}`,
    description: desc,
    type: 'profile',
    path: `/author/${a.id}`,
    authorName: a.nickname,
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'Person',
      name: a.nickname,
      description: desc,
    },
  }
})
</script>
