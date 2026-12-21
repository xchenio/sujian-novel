<template>
  <div class="mx-auto max-w-2xl">
    <form
      class="overflow-hidden rounded-2xl border border-paper-300/80 bg-white shadow-2xs"
      @submit.prevent="onCreate"
    >
      <!-- Unified Card Header (perfect left alignment with form fields below) -->
      <div class="flex flex-col justify-between gap-4 border-b border-paper-200 px-6 py-5 sm:flex-row sm:items-center sm:px-8 sm:py-6">
        <div>
          <h1 class="font-serif text-xl font-semibold text-ink-900 sm:text-2xl">
            {{ workType === 'single' ? `投稿新${singleLabel}` : `新建${collectionLabel}` }}
          </h1>
          <p class="mt-1 text-xs leading-relaxed text-ink-400">
            {{
              workType === 'single'
                ? '独立短篇小说、散文或随笔，创建后立即进入专注写作与自动草稿页。'
                : '适合长篇连载、散文集与系列合集，创建后可自由增删与排序章节。'
            }}
          </p>
        </div>

        <!-- Clean Segmented Type Switcher -->
        <div class="inline-flex shrink-0 self-start rounded-xl bg-paper-200/80 p-1 text-xs font-medium sm:self-center">
          <button
            type="button"
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="
              workType === 'single'
                ? 'bg-white text-ink-900 shadow-xs'
                : 'text-ink-500 hover:text-ink-900'
            "
            @click="switchWorkType('single')"
          >
            {{ singleLabel }}
          </button>
          <button
            type="button"
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="
              workType === 'collection'
                ? 'bg-white text-ink-900 shadow-xs'
                : 'text-ink-500 hover:text-ink-900'
            "
            @click="switchWorkType('collection')"
          >
            {{ collectionLabel }}
          </button>
        </div>
      </div>

      <!-- Aligned Form Body -->
      <div class="space-y-5 px-6 py-6 sm:px-8 sm:py-7">
        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">
            作品标题 <span class="text-rose-500">*</span>
          </label>
          <input
            v-model="title"
            type="text"
            required
            maxlength="200"
            :placeholder="workType === 'single' ? `输入${singleLabel}标题` : `输入${collectionLabel}名称`"
            class="w-full rounded-xl border border-paper-300 bg-paper-50/70 px-3.5 py-2.5 text-sm text-ink-900 placeholder:text-ink-400 transition focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <label class="mb-1.5 flex items-center justify-between text-xs font-medium text-ink-700">
            <span>
              导语 / 简介
              <span v-if="workType === 'collection'" class="text-rose-500">*</span>
            </span>
            <span
              class="font-normal text-[11px] tabular-nums"
              :class="summary.length > summaryMaxLength ? 'text-rose-500' : 'text-ink-400'"
            >
              {{
                workType === 'collection'
                  ? '投稿发布必填 · 存草稿可先留空'
                  : '选填 · 留空时首页自动展示正文开头'
              }}
              · {{ summary.length }} / {{ summaryMaxLength }} 字
            </span>
          </label>
          <textarea
            v-model="summary"
            rows="3"
            :maxlength="summaryMaxLength"
            :placeholder="
              workType === 'collection'
                ? '用一两句话介绍你的作品集主题（发布前必填）'
                : '选填：留空时首页卡片会自动展示正文开头'
            "
            class="w-full resize-none rounded-xl border border-paper-300 bg-paper-50/70 px-3.5 py-2.5 text-sm leading-relaxed text-ink-900 placeholder:text-ink-400 transition focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <!-- Balanced Grid: 1 column for single (no empty void), 2 columns for collection -->
        <div class="grid gap-4" :class="workType === 'collection' ? 'sm:grid-cols-2' : 'grid-cols-1'">
          <div>
            <label class="mb-1.5 flex items-center justify-between text-xs font-medium text-ink-700">
              <span>
                {{ workType === 'collection' ? `${collectionLabel}分类` : `${singleLabel}分类` }}
                <span class="text-rose-500">*</span>
              </span>
              <span class="font-normal text-[11px] text-ink-400">投稿发布必填 · 存草稿可先留空</span>
            </label>
            <select
              v-model="categoryId"
              class="w-full rounded-xl border border-paper-300 bg-paper-50/70 px-3.5 py-2.5 text-sm text-ink-900 transition focus:border-ink-900 focus:bg-white focus:outline-none"
            >
              <option :value="null">暂不指定（稍后投稿前必选）</option>
              <option v-for="c in scopedCategories" :key="c.id" :value="c.id">
                {{ c.name }}
              </option>
            </select>
          </div>

          <div v-if="workType === 'collection'">
            <label class="mb-1.5 block text-xs font-medium text-ink-700">连载状态</label>
            <select
              v-model="serialStatus"
              class="w-full rounded-xl border border-paper-300 bg-paper-50/70 px-3.5 py-2.5 text-sm text-ink-900 transition focus:border-ink-900 focus:bg-white focus:outline-none"
            >
              <option value="ongoing">连载中</option>
              <option value="completed">已完结</option>
            </select>
          </div>
        </div>

        <!-- Styled Cover Upload Dropzone (replaces ugly native file button) -->
        <div>
          <label class="mb-1.5 flex items-center justify-between text-xs font-medium text-ink-700">
            <span>封面图 <span class="text-rose-500">*</span></span>
            <span class="font-normal text-[11px] text-ink-400">投稿发布必填 · 存草稿可先留空</span>
          </label>
          <div class="flex items-center gap-4 rounded-xl border border-dashed border-paper-300 bg-paper-50/60 p-3.5 transition hover:border-ink-400">
            <div
              v-if="coverUrl"
              class="h-24 w-[72px] shrink-0 overflow-hidden rounded-lg border border-paper-300 bg-paper-200"
            >
              <SmartImg :src="coverUrl" alt="封面预览" class="h-full w-full object-cover" />
            </div>
            <div
              v-else
              class="flex h-20 w-16 shrink-0 flex-col items-center justify-center rounded-lg border border-paper-300/80 bg-white text-ink-400"
            >
              <ImagePlus class="h-5 w-5" />
            </div>

            <div class="min-w-0 flex-1 space-y-1.5">
              <div class="flex flex-wrap items-center gap-2">
                <label
                  class="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-paper-300 bg-white px-3 py-1.5 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900"
                >
                  <Upload class="h-3.5 w-3.5" />
                  <span>{{ uploading ? '上传优化中...' : coverUrl ? '更换封面' : '选择封面图片' }}</span>
                  <input
                    type="file"
                    accept="image/*"
                    class="hidden"
                    :disabled="uploading"
                    @change="onCoverUpload"
                  />
                </label>
                <button
                  v-if="coverUrl"
                  type="button"
                  class="rounded-lg px-2.5 py-1.5 text-xs text-ink-400 transition hover:bg-rose-50 hover:text-rose-600"
                  @click="coverUrl = ''"
                >
                  移除
                </button>
              </div>
              <p class="text-[11px] text-ink-400">
                推荐竖版比例（3:4），支持 JPG / PNG / WebP，上传后自动压缩优化。
              </p>
            </div>
          </div>
        </div>

        <!-- Custom Tags -->
        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">标签（可点选或输入自定义标签）</label>
          <EditorTagSelector v-model="selectedTags" :available-tags="allTags" />
        </div>
      </div>

      <!-- Clean Footer Action Bar -->
      <div class="flex items-center justify-end gap-2.5 border-t border-paper-200 bg-paper-50/50 px-6 py-4 sm:px-8">
        <NuxtLink
          to="/studio"
          class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-600 transition hover:border-ink-900 hover:text-ink-900 sm:text-sm"
        >
          取消
        </NuxtLink>
        <button
          type="submit"
          :disabled="creating || !title.trim()"
          class="rounded-xl bg-ink-900 px-5 py-2 text-xs font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-40 sm:text-sm"
        >
          {{ creating ? '创建草稿中...' : workType === 'single' ? '创建并进入写作' : '创建并管理章节' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
import { ImagePlus, Upload } from 'lucide-vue-next'
import type { Category, SerialStatus, StudioWorkDetail, Tag, WorkType } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const route = useRoute()
const router = useRouter()
const { singleLabel, collectionLabel, summaryMaxLength } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const workType = ref<WorkType>(route.query.type === 'collection' ? 'collection' : 'single')
const title = ref('')
const summary = ref('')
const categoryId = ref<number | null>(null)
const serialStatus = ref<SerialStatus>('ongoing')
const coverUrl = ref('')
const selectedTags = ref<string[]>([])
const uploading = ref(false)
const creating = ref(false)

const allCategories = ref<Category[]>([])
const allTags = ref<Tag[]>([])

const scopedCategories = computed(() =>
  allCategories.value.filter((c) => c.scope === 'both' || c.scope === workType.value),
)

// Keep workType in sync when switching between sidebar links (/studio/new?type=single <-> collection)
watch(
  () => route.query.type,
  (val) => {
    const next: WorkType = val === 'collection' ? 'collection' : 'single'
    if (workType.value !== next) {
      workType.value = next
      categoryId.value = null
    }
  },
)

function switchWorkType(next: WorkType) {
  if (workType.value === next) return
  workType.value = next
  categoryId.value = null
  router.replace({ query: { ...route.query, type: next } })
}

onMounted(async () => {
  try {
    const tax = await request<{ categories: Category[]; tags: Tag[] }>('/public/taxonomy')
    allCategories.value = tax.categories
    allTags.value = tax.tags
  } catch {
    // ignore
  }
})

async function onCoverUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await request<{ url: string; qiniu_synced?: boolean; storage?: string }>('/studio/uploads/cover', {
      method: 'POST',
      body: fd,
    })
    coverUrl.value = res.url
    toast.success(
      res.qiniu_synced
        ? '封面上传成功（已双存本地与七牛云）'
        : res.storage === 'local_fallback'
          ? '封面已保存至本地（七牛云暂不可用，已自动兜底）'
          : '封面上传成功',
    )
  } catch (err) {
    toast.error(extractErrorMessage(err, '封面上传失败'))
  } finally {
    uploading.value = false
    input.value = ''
  }
}

async function onCreate() {
  creating.value = true
  try {
    const created = await request<StudioWorkDetail>('/studio/works', {
      method: 'POST',
      body: {
        work_type: workType.value,
        title: title.value.trim(),
        summary: summary.value.trim() || null,
        category_id: categoryId.value,
        serial_status: workType.value === 'collection' ? serialStatus.value : null,
        cover_url: coverUrl.value || null,
        tag_names: selectedTags.value,
      },
    })
    toast.success('草稿已创建')
    if (workType.value === 'single') {
      router.push(`/studio/write/single/${created.id}`)
    } else {
      router.push(`/studio/collection/${created.id}`)
    }
  } catch (err) {
    toast.error(extractErrorMessage(err, '创建失败'))
  } finally {
    creating.value = false
  }
}
</script>
