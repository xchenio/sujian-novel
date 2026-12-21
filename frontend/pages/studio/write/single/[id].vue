<template>
  <div v-if="work" class="space-y-5">
    <!-- Top Sticky Action Bar -->
    <div class="sticky top-14 z-30 -mx-4 flex flex-wrap items-center justify-between gap-3 border-b border-paper-300/80 bg-paper-100/95 px-4 py-3 backdrop-blur lg:top-0 lg:mx-0 lg:rounded-2xl lg:border lg:bg-white/95">
      <div class="flex items-center gap-2.5">
        <NuxtLink to="/studio" class="rounded-lg border border-paper-300 bg-white px-2.5 py-1.5 text-xs text-ink-600 hover:text-ink-900">
          ← 返回
        </NuxtLink>
        <span class="rounded-full border px-2 py-0.5 text-[11px]" :class="statusMeta(work.status).cls">
          {{ statusMeta(work.status).label }}
        </span>
        <span v-if="work.has_pending_revision" class="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800">
          修订待审
        </span>
        <span class="text-xs text-ink-400">
          {{ saving ? '保存草稿中...' : lastSavedAt ? `已保存 ${lastSavedAt}` : dirty ? '有未保存改动' : '草稿已同步' }}
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          class="rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs font-medium text-ink-700 hover:border-ink-900"
          @click="showMeta = !showMeta"
        >
          {{ showMeta ? '收起设置' : '分类 / 标签 / 封面' }}
        </button>
        <button
          type="button"
          class="rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs font-medium text-ink-700 hover:border-ink-900"
          @click="showPreview = true"
        >
          预览
        </button>
        <button
          type="button"
          :disabled="saving"
          class="rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs font-medium text-ink-800 hover:border-ink-900 disabled:opacity-50"
          @click="saveDraft(true)"
        >
          保存草稿
        </button>
        <button
          type="button"
          :disabled="submitting"
          class="rounded-xl bg-ink-900 px-4 py-1.5 text-xs font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
          @click="submitWork"
        >
          {{ submitting ? '处理中...' : submitButtonLabel }}
        </button>
      </div>
    </div>

    <!-- Optional Metadata Panel -->
    <div v-if="showMeta" class="space-y-4 rounded-2xl border border-paper-300 bg-white p-5">
      <div class="grid gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">
            {{ singleLabel }}分类 <span class="text-rose-500">*</span>
            <span v-if="work.status === 'published'" class="ml-1 font-normal text-emerald-700">（修改分类免审直出）</span>
            <span v-else class="ml-1 font-normal text-ink-400">（投稿必填，存草稿可空）</span>
          </label>
          <select
            v-model="categoryId"
            class="w-full rounded-xl border bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
            :class="highlightMissing && !categoryId ? 'border-rose-400 ring-1 ring-rose-300' : 'border-paper-300'"
            @change="dirty = true"
          >
            <option :value="null">请选择分类</option>
            <option v-for="c in singleCategories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </div>

        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">
            封面图 <span class="text-rose-500">*</span>
            <span class="ml-1 font-normal text-ink-400">（投稿必填，存草稿可空）</span>
          </label>
          <div
            class="flex items-center gap-3 rounded-xl border p-2"
            :class="highlightMissing && !coverUrl ? 'border-rose-400 bg-rose-50/40 ring-1 ring-rose-300' : 'border-transparent'"
          >
            <SmartImg v-if="coverUrl" :src="coverUrl" alt="封面" class="h-12 w-9 rounded-md border border-paper-300 object-cover" />
            <label class="inline-flex cursor-pointer items-center rounded-lg border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:bg-white">
              <span>{{ coverUrl ? '更换封面' : '选择封面图' }}</span>
              <input type="file" accept="image/*" class="hidden" @change="onCoverUpload" />
            </label>
            <button
              v-if="coverUrl"
              type="button"
              class="text-xs text-ink-400 hover:text-rose-600"
              @click="coverUrl = ''; dirty = true"
            >
              移除
            </button>
          </div>
        </div>
      </div>

      <div>
        <label class="mb-1 flex items-center justify-between text-xs font-medium text-ink-700">
          <span>
            导语 / 简介
            <span class="ml-1 font-normal text-ink-400">（选填，留空时首页卡片自动展示正文开头）</span>
          </span>
          <span
            class="font-normal text-[11px] tabular-nums"
            :class="summary.length > summaryMaxLength ? 'text-rose-500' : 'text-ink-400'"
          >
            {{ summary.length }} / {{ summaryMaxLength }} 字
          </span>
        </label>
        <textarea
          v-model="summary"
          rows="2"
          :maxlength="summaryMaxLength"
          placeholder="选填：不填时首页卡片将自动展示正文开头..."
          class="w-full rounded-xl border bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
          :class="highlightMissing && summary.length > summaryMaxLength ? 'border-rose-400 ring-1 ring-rose-300' : 'border-paper-300'"
          @input="dirty = true"
        />
      </div>

      <div>
        <label class="mb-1 block text-xs font-medium text-ink-700">标签（支持自定义添加）</label>
        <EditorTagSelector v-model="selectedTags" :available-tags="allTags" @update:model-value="dirty = true" />
      </div>
    </div>

    <!-- Notice if editing already-published work as normal author -->
    <div
      v-if="work.status === 'published' && !isExemptFromReview"
      class="rounded-xl border px-4 py-2.5 text-xs"
      :class="
        features.review_published_body_edit || features.review_published_meta_edit
          ? 'border-amber-200 bg-amber-50/80 text-amber-900'
          : 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
      "
    >
      {{ publishedPolicyTip }}
    </div>

    <!-- Title + Focused Tiptap Editor -->
    <div class="space-y-4">
      <input
        v-model="title"
        type="text"
        maxlength="200"
        placeholder="在这里输入单篇标题..."
        class="w-full rounded-2xl border border-paper-300 bg-white px-5 py-4 font-serif text-xl font-semibold text-ink-900 placeholder:text-ink-400 focus:border-ink-900 focus:outline-none sm:text-2xl"
        @input="dirty = true"
      />

      <ClientOnly>
        <EditorRichEditor
          v-model="contentHtml"
          placeholder="开始写下这篇单篇的正文……系统每隔 20 秒会自动保存草稿。"
          @update:model-value="dirty = true"
        />
      </ClientOnly>
    </div>

    <EditorDraftPreviewModal
      :open="showPreview"
      :title="title"
      :subtitle="previewSubtitle"
      :summary="summary"
      :author-name="user?.nickname"
      :tags="selectedTags"
      :content-html="contentHtml"
      @close="showPreview = false"
    />
  </div>

  <div v-else-if="loading" class="py-16 text-center text-sm text-ink-400">加载草稿中...</div>
</template>

<script setup lang="ts">
import type { Category, StudioWorkDetail, Tag } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const route = useRoute()
const router = useRouter()
const { user, isExemptFromReview } = useAuth()
const { singleLabel, summaryMaxLength, features } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const workId = Number(route.params.id)
const work = ref<StudioWorkDetail | null>(null)
const loading = ref(true)
const saving = ref(false)
const submitting = ref(false)
const dirty = ref(false)
const showMeta = ref(false)
const showPreview = ref(false)
const highlightMissing = ref(false)
const lastSavedAt = ref('')

const title = ref('')
const summary = ref('')
const categoryId = ref<number | null>(null)
const coverUrl = ref('')
const selectedTags = ref<string[]>([])
const contentHtml = ref('')

const allCategories = ref<Category[]>([])
const allTags = ref<Tag[]>([])
const singleCategories = computed(() =>
  allCategories.value.filter((c) => c.scope === 'single' || c.scope === 'both'),
)
const previewSubtitle = computed(() => {
  const cat = singleCategories.value.find((c) => c.id === categoryId.value)
  return cat ? `${singleLabel.value} · ${cat.name}` : singleLabel.value
})

const submitButtonLabel = computed(() => {
  if (isExemptFromReview.value) {
    return work.value?.status === 'published' ? '免审更新上线' : '免审直接发布'
  }
  if (work.value?.status === 'published') {
    const bodyRev = features.value.review_published_body_edit
    const metaRev = features.value.review_published_meta_edit
    if (!bodyRev && !metaRev) return '发布更新'
    if (bodyRev && metaRev) return '提交编辑审核'
    return '提交更新'
  }
  return '提交编辑审核'
})

const publishedPolicyTip = computed(() => {
  const label = singleLabel.value
  const bodyRev = features.value.review_published_body_edit
  const metaRev = features.value.review_published_meta_edit
  if (bodyRev && metaRev) {
    return `该${label}已上线：调整分类保存即免审生效；修改标题、正文、封面、简介或标签将暂存于草稿，不影响线上阅读，点击提交经编辑审核通过后自动更新线上版本。`
  }
  if (bodyRev && !metaRev) {
    return `该${label}已上线：调整分类保存即免审生效，仅修改封面、简介或标签提交即可免审即时更新；修改标题与正文需经编辑审核通过后更新线上版本。`
  }
  if (!bodyRev && metaRev) {
    return `该${label}已上线：调整分类免审生效，仅修改标题与正文提交即可免审即时更新；修改封面、简介或标签需经编辑审核通过后更新线上版本。`
  }
  return `该${label}已上线：当前已开启已发布修改免审，调整分类保存即生效，点击「发布更新」即可即时同步最新内容到前台。`
})

async function loadAll() {
  loading.value = true
  try {
    const [w, tax] = await Promise.all([
      request<StudioWorkDetail>(`/studio/works/${workId}`),
      request<{ categories: Category[]; tags: Tag[] }>('/public/taxonomy'),
    ])
    work.value = w
    allCategories.value = tax.categories
    allTags.value = tax.tags

    title.value = w.draft_title || w.title
    summary.value = w.draft_summary ?? w.summary ?? ''
    categoryId.value = w.category?.id ?? null
    coverUrl.value = w.draft_cover_url || w.cover_url || ''
    selectedTags.value = Array.isArray(w.draft_tag_names)
      ? [...w.draft_tag_names]
      : (w.tags || []).map((t) => t.name)
    contentHtml.value = w.draft_content_html || w.content_html || ''
    dirty.value = false
  } catch (err) {
    toast.error(extractErrorMessage(err, '无法加载作品草稿'))
    router.push('/studio')
  } finally {
    loading.value = false
  }
}

function nowHHMMSS() {
  const d = new Date()
  return d.toTimeString().slice(0, 8)
}

async function saveDraft(manual = false) {
  if (!work.value || saving.value) return
  const prevCatId = work.value.category?.id ?? null
  const wasPublished = work.value.status === 'published'
  saving.value = true
  try {
    const updated = await request<StudioWorkDetail>(`/studio/works/${workId}/draft`, {
      method: 'PUT',
      body: {
        title: title.value.trim() || work.value.title,
        summary: summary.value,
        category_id: categoryId.value,
        clear_category: categoryId.value === null,
        cover_url: coverUrl.value || '',
        tag_names: selectedTags.value,
        content_html: contentHtml.value,
      },
    })
    work.value = updated
    dirty.value = false
    lastSavedAt.value = nowHHMMSS()
    if (manual) {
      toast.success(wasPublished && prevCatId !== categoryId.value ? '草稿已保存（分类调整已免审生效）' : '草稿已保存')
    }
  } catch (err) {
    if (manual) toast.error(extractErrorMessage(err, '草稿保存失败'))
  } finally {
    saving.value = false
  }
}

async function submitWork() {
  if (!work.value) return
  const missing: string[] = []
  if (!categoryId.value) missing.push('作品分类')
  if (!coverUrl.value.trim()) missing.push('封面图')
  if (missing.length || summary.value.trim().length > summaryMaxLength.value) {
    highlightMissing.value = true
    showMeta.value = true
    if (summary.value.trim().length > summaryMaxLength.value) {
      toast.error(`作品简介不能超过 ${summaryMaxLength.value} 字（当前 ${summary.value.trim().length} 字）`)
    } else {
      toast.error(`投稿发布前请先完善：${missing.join('、')}（保存草稿不受限制）`)
    }
    return
  }
  highlightMissing.value = false
  submitting.value = true
  try {
    await saveDraft(false)
    const res = await request<{ message: string; published_directly: boolean }>(
      `/studio/works/${workId}/submit`,
      { method: 'POST' },
    )
    toast.success(res.message)
    if (res.published_directly) {
      router.push(`/singles/${workId}`)
    } else {
      router.push('/studio?status=pending_review')
    }
  } catch (err) {
    toast.error(extractErrorMessage(err, '提交失败'))
  } finally {
    submitting.value = false
  }
}

async function onCoverUpload(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await request<{ url: string; qiniu_synced?: boolean; storage?: string }>('/studio/uploads/cover', { method: 'POST', body: fd })
    coverUrl.value = res.url
    dirty.value = true
    toast.success(
      res.qiniu_synced
        ? '封面已同步至本地与七牛云，记得保存草稿'
        : res.storage === 'local_fallback'
          ? '封面已保存至本地（七牛云暂不可用，已自动兜底），记得保存草稿'
          : '封面已更新，记得保存草稿',
    )
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

let autoSaveTimer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  loadAll()
  autoSaveTimer = setInterval(() => {
    if (dirty.value && !saving.value && !submitting.value) {
      saveDraft(false)
    }
  }, 20000)
})

onBeforeUnmount(() => {
  if (autoSaveTimer) clearInterval(autoSaveTimer)
})
</script>
