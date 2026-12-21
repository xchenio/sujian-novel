<template>
  <div class="space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">编辑审稿中心</h1>
      <p class="mt-1 text-xs text-ink-500">审核普通作者提交的单篇、新作品集、新章节及已发布稿件的修订版本（含封面图查验）</p>
    </div>

    <div class="grid gap-5 lg:grid-cols-12">
      <!-- Pending Queue List (compact 4-col width) -->
      <div class="space-y-2.5 lg:col-span-4">
        <div class="flex items-center justify-between text-xs font-medium text-ink-500">
          <span>待审队列（{{ queue.length }}）</span>
          <button class="text-ink-400 hover:text-ink-900" @click="loadQueue">刷新</button>
        </div>

        <div v-if="loading" class="py-10 text-center text-sm text-ink-400">加载队列中...</div>
        <div v-else-if="queue.length === 0" class="rounded-2xl border border-dashed border-paper-300 bg-white/70 py-12 text-center text-sm text-ink-400">
          当前没有待审核的稿件 🎉
        </div>

        <button
          v-for="item in queue"
          :key="`${item.target_type}-${item.target_id}`"
          class="flex w-full items-center gap-3 rounded-2xl border p-3.5 text-left transition"
          :class="
            selected?.target_type === item.target_type && selected?.target_id === item.target_id
              ? 'border-ink-900 bg-white shadow-xs'
              : 'border-paper-300/80 bg-white hover:border-ink-400'
          "
          @click="selectItem(item)"
        >
          <div
            v-if="item.cover_url"
            class="h-16 w-12 shrink-0 overflow-hidden rounded-lg border border-paper-200 bg-paper-100"
          >
            <SmartImg :src="item.cover_url" :alt="item.title" class="h-full w-full object-cover" />
          </div>
          <div
            v-else
            class="flex h-16 w-12 shrink-0 items-center justify-center rounded-lg border border-dashed border-paper-300 bg-paper-50 text-[10px] text-ink-400"
          >
            无封面
          </div>

          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span class="rounded-full bg-stone-100 px-2 py-0.5 text-stone-700">
                {{ item.target_type === 'chapter' ? '章节' : item.work_type === 'single' ? singleLabel : collectionLabel }}
              </span>
              <span v-if="item.is_revision" class="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800">修订版</span>
              <span class="text-ink-400">{{ formatDate(item.submitted_at) }}</span>
            </div>
            <div class="mt-1 truncate font-serif text-base font-semibold text-ink-900">{{ item.title }}</div>
            <div v-if="item.parent_work_title" class="mt-0.5 truncate text-xs text-ink-500">所属：《{{ item.parent_work_title }}》</div>
            <div class="mt-1 text-xs text-ink-400">
              作者：{{ item.author.nickname }} · {{ formatWords(item.word_count) }}
            </div>
          </div>
        </button>
      </div>

      <!-- Preview & Review Decision Panel (spacious 8-col width) -->
      <div class="lg:col-span-8">
        <div v-if="detail" class="space-y-5 rounded-2xl border border-paper-300 bg-white p-5 sm:p-6">
          <!-- Header + Vertically Centered Cover Image Preview -->
          <div class="flex flex-col gap-5 border-b border-paper-200 pb-5 sm:flex-row sm:items-center">
            <div class="shrink-0 self-center">
              <div
                v-if="detail.cover_url"
                class="group relative h-36 w-28 cursor-zoom-in overflow-hidden rounded-xl border border-paper-300 bg-paper-100"
                @click="zoomCover = detail.cover_url"
              >
                <SmartImg :src="detail.cover_url" :alt="detail.title" class="h-full w-full object-cover transition group-hover:scale-105" />
                <span class="absolute inset-x-0 bottom-0 bg-black/55 py-1 text-center text-[10px] text-white opacity-0 transition group-hover:opacity-100">
                  点击查看大图
                </span>
              </div>
              <div
                v-else
                class="flex h-36 w-28 flex-col items-center justify-center rounded-xl border border-dashed border-rose-200 bg-rose-50/50 text-center text-xs text-rose-500"
              >
                未上传封面
              </div>
            </div>

            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2 text-xs text-ink-500">
                <span>作者：{{ detail.author.nickname }}</span>
                <span v-if="detail.category">· 分类：{{ detail.category.name }}</span>
                <span v-else class="text-rose-500">· 未选分类</span>
                <span>· {{ formatWords(detail.word_count) }}</span>
              </div>

              <div class="mt-1.5 flex flex-wrap items-center justify-between gap-2">
                <h2 class="min-w-0 truncate font-serif text-xl font-semibold text-ink-900">{{ detail.title }}</h2>
                <div v-if="detail.tags?.length" class="flex flex-wrap items-center gap-1.5">
                  <span v-for="t in detail.tags" :key="t.id" class="rounded-full bg-paper-200 px-2 py-0.5 text-[11px] text-ink-600">
                    #{{ t.name }}
                  </span>
                </div>
              </div>

              <div
                class="mt-2.5 rounded-xl border border-paper-200/80 bg-paper-50/70 px-3.5 py-2.5 text-sm leading-relaxed sm:h-28 sm:overflow-y-auto"
                :class="detail.summary ? 'text-ink-600' : 'flex items-center text-xs text-ink-400'"
              >
                {{ detail.summary || '该作品未填写导语 / 简介' }}
              </div>
            </div>
          </div>

          <!-- Draft Content Preview -->
          <div>
            <div class="mb-2 text-xs font-medium text-ink-500">
              <template v-if="detail.target_type === 'work' && detail.work_type === 'collection'">
                {{ detail.is_revision ? '本次作品集信息修改说明' : '新作品集信息说明' }}
              </template>
              <template v-else>
                {{ detail.is_revision ? '本次提交的新版正文' : '投稿正文预览' }}
              </template>
            </div>
            <div
              class="reader-prose max-h-[460px] overflow-y-auto rounded-xl border border-paper-200 bg-paper-50 p-4 font-serif text-sm text-ink-900 [&_img]:my-3 [&_img]:max-w-full [&_img]:rounded-xl"
              v-html="detail.draft_content_html"
            />
          </div>

          <details v-if="detail.published_content_html" class="rounded-xl border border-paper-200 p-3 text-xs">
            <summary class="cursor-pointer font-medium text-ink-600">
              {{ detail.target_type === 'work' && detail.work_type === 'collection' ? '查看当前线上原版本信息（对比参考）' : '查看当前线上原版本正文（对比参考）' }}
            </summary>
            <div class="reader-prose mt-3 max-h-60 overflow-y-auto font-serif text-sm text-ink-600" v-html="detail.published_content_html" />
          </details>

          <!-- Review Action Box -->
          <div class="space-y-3 border-t border-paper-200 pt-4">
            <textarea
              v-model="reason"
              rows="2"
              placeholder="审核备注或退回修改理由（退回时必填）"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <div class="flex flex-wrap items-center justify-end gap-2.5">
              <button
                :disabled="processing"
                class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                @click="decide('reject')"
              >
                退回修改
              </button>
              <button
                :disabled="processing"
                class="rounded-xl bg-emerald-700 px-5 py-2 text-xs font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
                @click="decide('approve')"
              >
                通过并发布上线
              </button>
            </div>
          </div>
        </div>

        <div v-else class="flex h-64 items-center justify-center rounded-2xl border border-dashed border-paper-300 bg-white/50 text-sm text-ink-400">
          请在左侧选择一篇待审核稿件进行预览
        </div>
      </div>
    </div>

    <!-- Cover Fullscreen Zoom Lightbox -->
    <div
      v-if="zoomCover"
      class="fixed inset-0 z-[100] flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
      @click="zoomCover = ''"
    >
      <SmartImg
        :src="zoomCover"
        alt="封面大图"
        class="max-h-[85vh] max-w-[90vw] rounded-2xl border border-white/20 object-contain shadow-2xl"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { ReviewDetail, ReviewQueueItem } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'editor' })

const { singleLabel, collectionLabel } = useSiteConfig()
const { refreshPendingCount } = usePendingReviewCount()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const queue = ref<ReviewQueueItem[]>([])
const selected = ref<ReviewQueueItem | null>(null)
const detail = ref<ReviewDetail | null>(null)
const zoomCover = ref('')
const reason = ref('')
const loading = ref(true)
const processing = ref(false)

async function loadQueue() {
  loading.value = true
  try {
    queue.value = await request<ReviewQueueItem[]>('/editor/queue')
    await refreshPendingCount()
    if (queue.value.length && !selected.value) {
      await selectItem(queue.value[0])
    } else if (!queue.value.length) {
      selected.value = null
      detail.value = null
    }
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}

async function selectItem(item: ReviewQueueItem) {
  selected.value = item
  reason.value = ''
  try {
    detail.value = await request<ReviewDetail>(`/editor/queue/${item.target_type}/${item.target_id}`)
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function decide(action: 'approve' | 'reject') {
  if (!detail.value) return
  if (action === 'reject' && !reason.value.trim()) {
    toast.error('退回修改请填写具体理由')
    return
  }
  processing.value = true
  try {
    await request('/editor/review', {
      method: 'POST',
      body: {
        target_type: detail.value.target_type,
        target_id: detail.value.target_id,
        action,
        reason: reason.value.trim() || null,
      },
    })
    toast.success(action === 'approve' ? '审核已通过并上线' : '已退回给作者修改')
    selected.value = null
    detail.value = null
    await loadQueue()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    processing.value = false
  }
}

onMounted(loadQueue)
</script>
