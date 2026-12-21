<template>
  <div v-if="work" class="space-y-6">
    <!-- Top Header -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2.5">
        <NuxtLink to="/studio" class="rounded-lg border border-paper-300 bg-white px-2.5 py-1.5 text-xs text-ink-600">
          ← 返回列表
        </NuxtLink>
        <h1 class="font-serif text-xl font-semibold text-ink-900 sm:text-2xl">{{ work.title }}</h1>
        <span class="rounded-full border px-2 py-0.5 text-[11px]" :class="statusMeta(work.status).cls">
          {{ statusMeta(work.status).label }}
        </span>
        <span v-if="work.has_pending_revision" class="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800">
          信息修订待审
        </span>
      </div>

      <div class="flex items-center gap-2">
        <button
          v-if="work.status !== 'published'"
          class="rounded-xl border border-paper-300 bg-white px-3.5 py-1.5 text-xs font-medium text-ink-800 hover:border-ink-900"
          @click="submitCollection"
        >
          {{ isExemptFromReview ? '直接上线此集' : '提交集信息审核' }}
        </button>
        <NuxtLink
          v-else
          :to="`/collections/${work.id}`"
          class="rounded-xl border border-paper-300 bg-white px-3.5 py-1.5 text-xs font-medium text-ink-700 hover:border-ink-900"
        >
          查看前台目录
        </NuxtLink>
      </div>
    </div>

    <!-- Collection Metadata Editor -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5">
      <div class="mb-4 flex items-center justify-between">
        <h2 class="text-sm font-semibold text-ink-900">作品集信息</h2>
        <button
          :disabled="savingMeta"
          class="rounded-lg bg-ink-900 px-3.5 py-1.5 text-xs font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
          @click="saveMeta"
        >
          {{ savingMeta ? '保存中...' : '保存集设置' }}
        </button>
      </div>

      <div
        v-if="work.status === 'published' && !isExemptFromReview"
        class="mb-4 rounded-xl border px-3.5 py-2.5 text-xs"
        :class="
          features.review_published_meta_edit
            ? 'border-amber-200 bg-amber-50/80 text-amber-900'
            : 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
        "
      >
        <template v-if="features.review_published_meta_edit">
          该{{ collectionLabel }}已上线：调整分类与连载状态保存即刻免审生效；修改名称、简介、封面或标签将提交编辑审核，审核期间线上保持原版。
        </template>
        <template v-else>
          该{{ collectionLabel }}已上线：调整分类、连载状态及名称/简介/封面/标签保存后均免审即时生效。
        </template>
      </div>

      <div class="grid gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1 block text-xs text-ink-600">名称</label>
          <input
            v-model="metaTitle"
            type="text"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="mb-1 block text-xs text-ink-600">
              {{ collectionLabel }}分类 <span class="text-rose-500">*</span>
              <span v-if="work.status === 'published'" class="ml-1 text-[11px] text-emerald-700">（免审）</span>
            </label>
            <select
              v-model="metaCategoryId"
              class="w-full rounded-xl border bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
              :class="highlightMissing && !metaCategoryId ? 'border-rose-400 ring-1 ring-rose-300' : 'border-paper-300'"
            >
              <option :value="null">未分类</option>
              <option v-for="c in collectionCategories" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">
              连载状态
              <span v-if="work.status === 'published'" class="ml-1 text-[11px] text-emerald-700">（免审）</span>
            </label>
            <select
              v-model="metaSerialStatus"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
            >
              <option value="ongoing">连载中</option>
              <option value="completed">已完结</option>
            </select>
          </div>
        </div>
      </div>

      <div class="mt-3 grid gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1 flex items-center justify-between text-xs text-ink-600">
            <span>
              简介 <span class="text-rose-500">*</span>
              <span class="ml-1 text-[11px] text-ink-400">（发布必填，存草稿可空）</span>
            </span>
            <span
              class="text-[11px] tabular-nums"
              :class="metaSummary.length > summaryMaxLength ? 'text-rose-500' : 'text-ink-400'"
            >
              {{ metaSummary.length }} / {{ summaryMaxLength }} 字
            </span>
          </label>
          <textarea
            v-model="metaSummary"
            rows="3"
            :maxlength="summaryMaxLength"
            placeholder="简要介绍本作品集内容（发布前必填）..."
            class="w-full rounded-xl border bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            :class="highlightMissing && (!metaSummary.trim() || metaSummary.length > summaryMaxLength) ? 'border-rose-400 ring-1 ring-rose-300' : 'border-paper-300'"
          />
        </div>

        <div>
          <label class="mb-1 block text-xs text-ink-600">
            封面图 <span class="text-rose-500">*</span>
            <span class="ml-1 text-[11px] text-ink-400">（发布必填，存草稿可空）</span>
          </label>
          <div
            class="flex items-center gap-3 rounded-xl border border-dashed p-2.5"
            :class="highlightMissing && !metaCoverUrl.trim() ? 'border-rose-400 bg-rose-50/40 ring-1 ring-rose-300' : 'border-paper-300 bg-paper-50/70'"
          >
            <SmartImg v-if="metaCoverUrl" :src="metaCoverUrl" alt="封面" class="h-16 w-12 rounded-lg border border-paper-300 object-cover" />
            <div v-else class="flex h-16 w-12 items-center justify-center rounded-lg border border-paper-300 bg-white text-[10px] text-ink-400">
              无封面
            </div>
            <div class="space-y-1">
              <div class="flex items-center gap-2">
                <label class="inline-flex cursor-pointer items-center rounded-lg border border-paper-300 bg-white px-3 py-1 text-xs font-medium text-ink-700 hover:border-ink-900">
                  <span>{{ uploadingCover ? '上传中...' : metaCoverUrl ? '更换封面' : '选择封面图' }}</span>
                  <input type="file" accept="image/*" class="hidden" :disabled="uploadingCover" @change="onCoverUpload" />
                </label>
                <button
                  v-if="metaCoverUrl"
                  type="button"
                  class="text-xs text-ink-400 hover:text-rose-600"
                  @click="metaCoverUrl = ''"
                >
                  移除
                </button>
              </div>
              <p class="text-[11px] text-ink-400">修改封面后点击右上角「保存集设置」生效</p>
            </div>
          </div>
        </div>
      </div>

      <div class="mt-3">
        <label class="mb-1 block text-xs text-ink-600">标签</label>
        <EditorTagSelector v-model="metaTags" :available-tags="allTags" />
      </div>
    </section>

    <!-- Chapters Management -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5">
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">章节 / 篇目管理（共 {{ work.chapters.length }} 篇）</h2>
          <p class="mt-0.5 text-xs text-ink-400">可随时新建草稿章节，调整顺序后自动生效</p>
        </div>

        <form class="flex items-center gap-2" @submit.prevent="addChapter">
          <input
            v-model="newChapterTitle"
            type="text"
            placeholder="输入新章节标题，如：第三章 夜航"
            class="w-56 rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs focus:border-ink-900 focus:bg-white focus:outline-none sm:w-64"
          />
          <button
            type="submit"
            :disabled="addingChapter || !newChapterTitle.trim()"
            class="shrink-0 rounded-xl bg-ink-900 px-3.5 py-1.5 text-xs font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
          >
            + 新建章节草稿
          </button>
        </form>
      </div>

      <div v-if="work.chapters.length" class="divide-y divide-paper-200">
        <div
          v-for="(ch, idx) in work.chapters"
          :key="ch.id"
          class="flex flex-col justify-between gap-3 py-3.5 sm:flex-row sm:items-center"
        >
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs text-ink-400">#{{ idx + 1 }}</span>
              <span class="truncate text-sm font-medium text-ink-900">{{ ch.title }}</span>
              <span class="rounded-full border px-2 py-0.5 text-[10px]" :class="statusMeta(ch.status).cls">
                {{ statusMeta(ch.status).label }}
              </span>
              <span v-if="ch.has_pending_revision" class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] text-amber-800">
                修订待审
              </span>
            </div>
            <div class="mt-1 text-xs text-ink-400">
              {{ formatWords(ch.word_count) }} · 更新于 {{ formatDate(ch.updated_at) }}
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-1.5 text-xs">
            <button
              :disabled="idx === 0"
              class="rounded-lg border border-paper-300 px-2 py-1 text-ink-600 hover:bg-paper-100 disabled:opacity-30"
              title="上移"
              @click="moveChapter(idx, -1)"
            >
              ↑
            </button>
            <button
              :disabled="idx === work.chapters.length - 1"
              class="rounded-lg border border-paper-300 px-2 py-1 text-ink-600 hover:bg-paper-100 disabled:opacity-30"
              title="下移"
              @click="moveChapter(idx, 1)"
            >
              ↓
            </button>
            <NuxtLink
              :to="`/studio/write/chapter/${ch.id}`"
              class="rounded-lg bg-ink-900 px-3 py-1.5 font-medium text-paper-50 hover:bg-ink-700"
            >
              写作 / 编辑
            </NuxtLink>
            <button
              class="rounded-lg border border-rose-200 px-2.5 py-1.5 text-rose-600 hover:bg-rose-50"
              @click="removeChapter(ch.id, ch.title)"
            >
              删除
            </button>
          </div>
        </div>
      </div>

      <div v-else class="py-10 text-center text-sm text-ink-400">
        还没有章节，在上方输入第一章标题即可开始连载。
      </div>
    </section>
  </div>
  <div v-else class="py-16 text-center text-sm text-ink-400">加载中...</div>
</template>

<script setup lang="ts">
import type { Category, SerialStatus, StudioChapterDetail, StudioWorkDetail, Tag } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const route = useRoute()
const router = useRouter()
const { isExemptFromReview } = useAuth()
const { summaryMaxLength, collectionLabel, features } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const workId = Number(route.params.id)
const work = ref<StudioWorkDetail | null>(null)
const allCategories = ref<Category[]>([])
const allTags = ref<Tag[]>([])

const metaTitle = ref('')
const metaSummary = ref('')
const metaCategoryId = ref<number | null>(null)
const metaSerialStatus = ref<SerialStatus>('ongoing')
const metaCoverUrl = ref('')
const metaTags = ref<string[]>([])
const savingMeta = ref(false)
const uploadingCover = ref(false)
const highlightMissing = ref(false)

const newChapterTitle = ref('')
const addingChapter = ref(false)

const collectionCategories = computed(() =>
  allCategories.value.filter((c) => c.scope === 'collection' || c.scope === 'both'),
)

async function load() {
  try {
    const [w, tax] = await Promise.all([
      request<StudioWorkDetail>(`/studio/works/${workId}`),
      request<{ categories: Category[]; tags: Tag[] }>('/public/taxonomy'),
    ])
    work.value = w
    allCategories.value = tax.categories
    allTags.value = tax.tags
    metaTitle.value = w.draft_title || w.title
    metaSummary.value = w.draft_summary ?? w.summary ?? ''
    metaCategoryId.value = w.category?.id ?? null
    metaSerialStatus.value = w.serial_status || 'ongoing'
    metaCoverUrl.value = w.draft_cover_url || w.cover_url || ''
    metaTags.value = Array.isArray(w.draft_tag_names)
      ? [...w.draft_tag_names]
      : (w.tags || []).map((t) => t.name)
  } catch (err) {
    toast.error(extractErrorMessage(err))
    router.push('/studio')
  }
}

onMounted(load)

async function onCoverUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploadingCover.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await request<{ url: string; qiniu_synced?: boolean; storage?: string }>('/studio/uploads/cover', { method: 'POST', body: fd })
    metaCoverUrl.value = res.url
    toast.success(
      res.qiniu_synced
        ? '封面已双存至本地与七牛云，请点击「保存集设置」保存'
        : res.storage === 'local_fallback'
          ? '封面已保存至本地（七牛云暂不可用，已自动兜底），请点击「保存集设置」保存'
          : '封面已上传，请点击「保存集设置」保存',
    )
  } catch (err) {
    toast.error(extractErrorMessage(err, '封面上传失败'))
  } finally {
    uploadingCover.value = false
    input.value = ''
  }
}

function validatePublishFields(): boolean {
  const missing: string[] = []
  if (!metaCategoryId.value) missing.push(`${collectionLabel.value}分类`)
  if (!metaCoverUrl.value.trim()) missing.push('封面图')
  if (!metaSummary.value.trim()) missing.push('简介')
  if (missing.length) {
    highlightMissing.value = true
    toast.error(`发布或更新已上线${collectionLabel.value}前请先完善：${missing.join('、')}`)
    return false
  }
  if (metaSummary.value.trim().length > summaryMaxLength.value) {
    highlightMissing.value = true
    toast.error(`作品简介不能超过 ${summaryMaxLength.value} 字`)
    return false
  }
  highlightMissing.value = false
  return true
}

async function saveMeta(): Promise<boolean> {
  if (work.value?.status === 'published' && !validatePublishFields()) {
    return false
  }
  savingMeta.value = true
  try {
    const updated = await request<StudioWorkDetail>(`/studio/works/${workId}`, {
      method: 'PATCH',
      body: {
        title: metaTitle.value.trim(),
        summary: metaSummary.value,
        category_id: metaCategoryId.value,
        clear_category: metaCategoryId.value === null,
        serial_status: metaSerialStatus.value,
        cover_url: metaCoverUrl.value || '',
        tag_names: metaTags.value,
      },
    })
    work.value = updated
    toast.success(updated.notice || '作品集信息已保存')
    return true
  } catch (err) {
    toast.error(extractErrorMessage(err))
    return false
  } finally {
    savingMeta.value = false
  }
}

async function submitCollection() {
  if (!validatePublishFields()) return
  const saved = await saveMeta()
  if (!saved) return
  try {
    const res = await request<{ message: string }>(`/studio/works/${workId}/submit`, { method: 'POST' })
    toast.success(res.message)
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function addChapter() {
  if (!newChapterTitle.value.trim()) return
  addingChapter.value = true
  try {
    const ch = await request<StudioChapterDetail>(`/studio/works/${workId}/chapters`, {
      method: 'POST',
      body: { title: newChapterTitle.value.trim(), content_html: '' },
    })
    newChapterTitle.value = ''
    toast.success('章节草稿已创建')
    router.push(`/studio/write/chapter/${ch.id}`)
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    addingChapter.value = false
  }
}

async function moveChapter(idx: number, delta: number) {
  if (!work.value) return
  const list = [...work.value.chapters]
  const target = idx + delta
  if (target < 0 || target >= list.length) return
  ;[list[idx], list[target]] = [list[target], list[idx]]
  work.value.chapters = list
  try {
    await request(`/studio/works/${workId}/chapters/reorder`, {
      method: 'PATCH',
      body: { chapter_ids: list.map((c) => c.id) },
    })
  } catch (err) {
    toast.error(extractErrorMessage(err))
    await load()
  }
}

async function removeChapter(chId: number, title: string) {
  if (!confirm(`确定删除章节《${title}》吗？`)) return
  try {
    await request(`/studio/chapters/${chId}`, { method: 'DELETE' })
    toast.success('章节已删除')
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}
</script>
