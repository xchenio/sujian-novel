<template>
  <div v-if="chapter" class="space-y-5">
    <div class="sticky top-14 z-30 -mx-4 flex flex-wrap items-center justify-between gap-3 border-b border-paper-300/80 bg-paper-100/95 px-4 py-3 backdrop-blur lg:top-0 lg:mx-0 lg:rounded-2xl lg:border lg:bg-white/95">
      <div class="flex items-center gap-2.5">
        <NuxtLink
          :to="`/studio/collection/${chapter.work_id}`"
          class="rounded-lg border border-paper-300 bg-white px-2.5 py-1.5 text-xs text-ink-600 hover:text-ink-900"
        >
          ← 返回目录
        </NuxtLink>
        <span class="rounded-full border px-2 py-0.5 text-[11px]" :class="statusMeta(chapter.status).cls">
          {{ statusMeta(chapter.status).label }}
        </span>
        <span v-if="chapter.has_pending_revision" class="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800">
          修订待审
        </span>
        <span class="text-xs text-ink-400">
          {{ saving ? '保存草稿中...' : lastSavedAt ? `已保存 ${lastSavedAt}` : dirty ? '有未保存改动' : '已同步' }}
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-2">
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
          @click="submitChapter"
        >
          {{ submitting ? '处理中...' : submitButtonLabel }}
        </button>
      </div>
    </div>

    <div
      v-if="chapter.status === 'published' && !isExemptFromReview"
      class="rounded-xl border px-4 py-2.5 text-xs"
      :class="
        features.review_published_body_edit
          ? 'border-amber-200 bg-amber-50/80 text-amber-900'
          : 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
      "
    >
      <template v-if="features.review_published_body_edit">
        该章节已发布：修改内容将保存为修订草稿，提交审核通过后再更新线上正文。
      </template>
      <template v-else>
        该章节已发布：当前已开启已发布正文修改免审，修改完成后点击「发布更新」即可即时同步上线。
      </template>
    </div>

    <div class="space-y-4">
      <input
        v-model="title"
        type="text"
        maxlength="200"
        placeholder="输入章节标题..."
        class="w-full rounded-2xl border border-paper-300 bg-white px-5 py-4 font-serif text-xl font-semibold text-ink-900 focus:border-ink-900 focus:outline-none sm:text-2xl"
        @input="dirty = true"
      />

      <ClientOnly>
        <EditorRichEditor
          v-model="contentHtml"
          placeholder="开始书写本章节正文……每 20 秒自动保存草稿。"
          @update:model-value="dirty = true"
        />
      </ClientOnly>
    </div>

    <EditorDraftPreviewModal
      :open="showPreview"
      :title="title"
      subtitle="章节草稿预览"
      :author-name="user?.nickname"
      :content-html="contentHtml"
      @close="showPreview = false"
    />
  </div>
  <div v-else class="py-16 text-center text-sm text-ink-400">加载章节草稿中...</div>
</template>

<script setup lang="ts">
import type { StudioChapterDetail } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const route = useRoute()
const router = useRouter()
const { user, isExemptFromReview } = useAuth()
const { features } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const chapterId = Number(route.params.id)
const chapter = ref<StudioChapterDetail | null>(null)
const title = ref('')
const contentHtml = ref('')
const saving = ref(false)
const submitting = ref(false)
const dirty = ref(false)
const showPreview = ref(false)
const lastSavedAt = ref('')

const submitButtonLabel = computed(() => {
  if (isExemptFromReview.value) {
    return chapter.value?.status === 'published' ? '免审更新上线' : '免审直接发布'
  }
  if (chapter.value?.status === 'published' && !features.value.review_published_body_edit) {
    return '发布更新'
  }
  return '提交编辑审核'
})

async function load() {
  try {
    const ch = await request<StudioChapterDetail>(`/studio/chapters/${chapterId}`)
    chapter.value = ch
    title.value = ch.draft_title || ch.title
    contentHtml.value = ch.draft_content_html || ch.content_html || ''
    dirty.value = false
  } catch (err) {
    toast.error(extractErrorMessage(err))
    router.push('/studio')
  }
}

async function saveDraft(manual = false) {
  if (!chapter.value || saving.value) return
  saving.value = true
  try {
    chapter.value = await request<StudioChapterDetail>(`/studio/chapters/${chapterId}/draft`, {
      method: 'PUT',
      body: {
        title: title.value.trim() || chapter.value.title,
        content_html: contentHtml.value,
      },
    })
    dirty.value = false
    lastSavedAt.value = new Date().toTimeString().slice(0, 8)
    if (manual) toast.success('章节草稿已保存')
  } catch (err) {
    if (manual) toast.error(extractErrorMessage(err))
  } finally {
    saving.value = false
  }
}

async function submitChapter() {
  submitting.value = true
  try {
    await saveDraft(false)
    const res = await request<{ message: string; published_directly: boolean }>(
      `/studio/chapters/${chapterId}/submit`,
      { method: 'POST' },
    )
    toast.success(res.message)
    if (res.published_directly && chapter.value) {
      router.push(`/collections/${chapter.value.work_id}/chapters/${chapterId}`)
    } else if (chapter.value) {
      router.push(`/studio/collection/${chapter.value.work_id}`)
    } else {
      await load()
    }
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    submitting.value = false
  }
}

let timer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  load()
  timer = setInterval(() => {
    if (dirty.value && !saving.value && !submitting.value) saveDraft(false)
  }, 20000)
})
onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>
