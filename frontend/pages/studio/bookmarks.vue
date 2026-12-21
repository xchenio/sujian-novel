<template>
  <div class="space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">我的书架</h1>
      <p class="mt-1 text-xs text-ink-500">收藏的单篇与连载集，跨设备同步阅读进度</p>
    </div>

    <div v-if="loading" class="py-12 text-center text-sm text-ink-400">加载中...</div>
    <div v-else-if="items.length" class="space-y-3">
      <div
        v-for="b in items"
        :key="b.work_id"
        class="flex flex-col justify-between gap-3 rounded-2xl border border-paper-300/80 bg-white p-4 sm:flex-row sm:items-center"
      >
        <div>
          <div class="text-xs text-ink-400">
            {{ b.work.work_type === 'single' ? '单篇' : '集' }} · {{ b.work.author.nickname }}
          </div>
          <NuxtLink
            :to="
              b.work.work_type === 'single'
                ? `/singles/${b.work_id}`
                : b.last_chapter_id
                  ? `/collections/${b.work_id}/chapters/${b.last_chapter_id}`
                  : `/collections/${b.work_id}`
            "
            class="mt-1 block font-serif text-base font-semibold text-ink-900 hover:text-accent-600"
          >
            {{ b.work.title }}
          </NuxtLink>
          <div class="mt-1 text-xs text-ink-400">上次阅读：{{ formatDate(b.updated_at) }}</div>
        </div>

        <div class="flex items-center gap-2 text-xs">
          <NuxtLink
            :to="
              b.work.work_type === 'single'
                ? `/singles/${b.work_id}`
                : b.last_chapter_id
                  ? `/collections/${b.work_id}/chapters/${b.last_chapter_id}`
                  : `/collections/${b.work_id}`
            "
            class="rounded-lg bg-ink-900 px-3.5 py-1.5 text-paper-50"
          >
            继续阅读
          </NuxtLink>
          <button
            class="rounded-lg border border-paper-300 px-3 py-1.5 text-ink-600 hover:border-rose-300 hover:text-rose-600"
            @click="remove(b.work_id)"
          >
            移出
          </button>
        </div>
      </div>
    </div>
    <div v-else class="rounded-2xl border border-dashed border-paper-300 bg-white/60 py-14 text-center text-sm text-ink-400">
      书架还是空的，去首页逛逛吧。
    </div>
  </div>
</template>

<script setup lang="ts">
import type { BookmarkItem } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const { request } = useApi()
const toast = useToast()
const items = ref<BookmarkItem[]>([])
const loading = ref(true)

async function load() {
  loading.value = true
  try {
    items.value = await request<BookmarkItem[]>('/bookmarks')
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function remove(workId: number) {
  await request(`/bookmarks/${workId}`, { method: 'DELETE' })
  toast.success('已移出书架')
  await load()
}
</script>
