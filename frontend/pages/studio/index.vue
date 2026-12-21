<template>
  <div class="space-y-6">
    <!-- Top Header -->
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">我的作品与草稿</h1>
        <p class="mt-1 text-xs text-ink-500">
          <span v-if="isExemptFromReview" class="text-amber-700">
            你当前为「{{ roleMeta(user?.role)?.label }}」，发布单篇与章节均免审直出。
          </span>
          <span v-else>
            你当前为「作者」，可随时保存草稿，提交后由编辑审核上线。
          </span>
        </p>
      </div>

      <div class="flex items-center gap-2">
        <NuxtLink
          to="/studio/new?type=single"
          class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 transition hover:bg-ink-700 sm:text-sm"
        >
          + 投稿{{ singleLabel }}
        </NuxtLink>
        <NuxtLink
          to="/studio/new?type=collection"
          class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-800 transition hover:border-ink-900 sm:text-sm"
        >
          + 新建{{ collectionLabel }}
        </NuxtLink>
      </div>
    </div>

    <!-- Filter Pills -->
    <div class="flex flex-wrap items-center gap-2 text-xs">
      <button
        v-for="tab in tabs"
        :key="tab.value"
        class="rounded-full border px-3.5 py-1.5 transition"
        :class="
          filter === tab.value
            ? 'border-ink-900 bg-ink-900 text-paper-50'
            : 'border-paper-300 bg-white text-ink-600 hover:border-ink-500'
        "
        @click="setFilter(tab.value)"
      >
        {{ tab.label }}
        <span v-if="countByStatus(tab.value) > 0" class="ml-1 opacity-75">({{ countByStatus(tab.value) }})</span>
      </button>
    </div>

    <!-- Pending Review Status Banner -->
    <div
      v-if="filter === 'pending_review'"
      class="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-200/80 bg-amber-50/70 px-4 py-3 text-xs text-amber-900"
    >
      <span>以下稿件已提交编辑审核，审核通过后将自动发布上线；如需修改建议，编辑会通过「审稿反馈」告知。</span>
      <NuxtLink to="/studio/reviews" class="shrink-0 font-medium underline underline-offset-2">
        查看审稿反馈 →
      </NuxtLink>
    </div>

    <!-- Works Table / Card List -->
    <div v-if="loading" class="py-12 text-center text-sm text-ink-400">加载中...</div>
    <div v-else-if="filteredWorks.length" class="space-y-3">
      <div
        v-for="w in filteredWorks"
        :key="w.id"
        class="flex flex-col justify-between gap-4 rounded-2xl border border-paper-300/80 bg-white p-4 sm:flex-row sm:items-center sm:p-5"
      >
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span
              class="rounded-full px-2 py-0.5 font-medium"
              :class="w.work_type === 'single' ? 'bg-stone-100 text-stone-700' : 'bg-amber-50 text-amber-800'"
            >
              {{ w.work_type === 'single' ? singleLabel : collectionLabel }}
            </span>
            <span class="rounded-full border px-2 py-0.5" :class="statusMeta(w.status).cls">
              {{ statusMeta(w.status).label }}
            </span>
            <span v-if="w.has_pending_revision" class="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800">
              修订版待审
            </span>
            <span v-if="w.category" class="text-ink-400">· {{ w.category.name }}</span>
          </div>

          <h3 class="mt-1.5 truncate font-serif text-base font-semibold text-ink-900">{{ w.title }}</h3>
          <div class="mt-1 flex flex-wrap items-center gap-3 text-xs text-ink-400">
            <span>{{ formatWords(w.word_count) }}</span>
            <span v-if="w.work_type === 'collection'">共 {{ w.chapter_count }} 篇</span>
            <span>更新于 {{ formatDate(w.updated_at) }}</span>
          </div>
        </div>

        <div class="flex shrink-0 flex-wrap items-center gap-2 text-xs">
          <NuxtLink
            :to="w.work_type === 'single' ? `/studio/write/single/${w.id}` : `/studio/collection/${w.id}`"
            class="rounded-lg bg-ink-900 px-3.5 py-1.5 font-medium text-paper-50 hover:bg-ink-700"
          >
            {{ w.work_type === 'single' ? '编辑草稿' : '管理章节' }}
          </NuxtLink>
          <NuxtLink
            v-if="w.status === 'published'"
            :to="w.work_type === 'single' ? `/singles/${w.id}` : `/collections/${w.id}`"
            class="rounded-lg border border-paper-300 bg-paper-50 px-3 py-1.5 text-ink-700 hover:border-ink-900"
          >
            查看线上
          </NuxtLink>
          <button
            class="rounded-lg border border-rose-200 px-3 py-1.5 text-rose-600 hover:bg-rose-50"
            @click="deleteWork(w.id, w.title)"
          >
            删除
          </button>
        </div>
      </div>
    </div>

    <div v-else class="rounded-2xl border border-dashed border-paper-300 bg-white/70 py-14 text-center text-sm text-ink-400">
      这里还没有作品，点击右上角开始创作吧。
    </div>
  </div>
</template>

<script setup lang="ts">
import type { WorkCard } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const route = useRoute()
const router = useRouter()
const { user, isExemptFromReview, roleMeta } = useAuth()
const { singleLabel, collectionLabel } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const works = ref<WorkCard[]>([])
const loading = ref(true)
const validTabs = ['all', 'draft', 'pending_review', 'published', 'rejected']
const filter = ref(validTabs.includes(String(route.query.status || '')) ? String(route.query.status) : 'all')

watch(
  () => route.query.status,
  (val) => {
    const s = String(val || 'all')
    if (validTabs.includes(s)) filter.value = s
  },
)

function setFilter(val: string) {
  filter.value = val
  const next = { ...route.query }
  if (val === 'all') delete next.status
  else next.status = val
  router.replace({ query: next })
}

function countByStatus(val: string) {
  if (val === 'all') return works.value.length
  if (val === 'pending_review') {
    return works.value.filter((w) => w.status === 'pending_review' || w.has_pending_revision).length
  }
  return works.value.filter((w) => w.status === val).length
}

const tabs = [
  { label: '全部', value: 'all' },
  { label: '草稿箱', value: 'draft' },
  { label: '待审核', value: 'pending_review' },
  { label: '已发布', value: 'published' },
  { label: '已退回', value: 'rejected' },
]

async function loadWorks() {
  loading.value = true
  try {
    works.value = await request<WorkCard[]>('/studio/works')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}

onMounted(loadWorks)

const filteredWorks = computed(() => {
  if (filter.value === 'all') return works.value
  if (filter.value === 'pending_review') {
    return works.value.filter((w) => w.status === 'pending_review' || w.has_pending_revision)
  }
  return works.value.filter((w) => w.status === filter.value)
})

async function deleteWork(id: number, title: string) {
  if (!confirm(`确定永久删除《${title}》吗？删除后无法恢复。`)) return
  try {
    await request(`/studio/works/${id}`, { method: 'DELETE' })
    toast.success('作品已删除')
    await loadWorks()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}
</script>
