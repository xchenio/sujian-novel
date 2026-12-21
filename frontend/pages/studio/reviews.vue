<template>
  <div class="space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">审稿反馈</h1>
      <p class="mt-1 text-xs text-ink-500">查看编辑对你投稿稿件的审核通过、退回修改意见或下架记录</p>
    </div>

    <div v-if="loading" class="py-12 text-center text-sm text-ink-400">加载中...</div>
    <div v-else-if="records.length" class="space-y-3">
      <div
        v-for="r in records"
        :key="r.id"
        class="rounded-2xl border border-paper-300/80 bg-white p-4 sm:p-5"
      >
        <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div class="flex items-center gap-2">
            <span
              class="rounded-full px-2.5 py-0.5 font-medium"
              :class="{
                'bg-emerald-50 text-emerald-700': r.action === 'approve',
                'bg-rose-50 text-rose-700': r.action === 'reject',
                'bg-stone-100 text-stone-700': r.action === 'unpublish',
              }"
            >
              {{ r.action === 'approve' ? '审核通过' : r.action === 'reject' ? '退回修改' : '已下架' }}
            </span>
            <span class="font-medium text-ink-900">{{ r.target_title }}</span>
          </div>
          <span class="text-ink-400">{{ formatDate(r.created_at) }}</span>
        </div>

        <p v-if="r.reason" class="mt-2.5 rounded-xl bg-paper-100 px-3.5 py-2.5 text-sm text-ink-700">
          编辑意见：{{ r.reason }}
        </p>
        <div class="mt-2 text-xs text-ink-400">
          审核编辑：{{ r.reviewer?.nickname || '系统编辑' }}
        </div>
      </div>
    </div>
    <div v-else class="rounded-2xl border border-dashed border-paper-300 bg-white/60 py-14 text-center text-sm text-ink-400">
      暂无审稿反馈记录
    </div>
  </div>
</template>

<script setup lang="ts">
import type { ReviewRecord } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const { request } = useApi()
const records = ref<ReviewRecord[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    records.value = await request<ReviewRecord[]>('/studio/reviews')
  } finally {
    loading.value = false
  }
})
</script>
