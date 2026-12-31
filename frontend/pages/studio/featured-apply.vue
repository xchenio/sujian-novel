<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">申请成为特约作者</h1>
      <p class="mt-1 text-xs text-ink-500">
        特约作者享有单篇与章节<strong>免审核直出</strong>及专属「特约作者」徽章权益，由超级管理员人工审批授予
      </p>
    </div>

    <!-- Perks Banner -->
    <section class="grid gap-3 sm:grid-cols-3 text-xs">
      <div class="rounded-2xl border border-paper-300/80 bg-white p-4">
        <div class="font-semibold text-ink-900">1. 免审核直接上线</div>
        <p class="mt-1 leading-relaxed text-ink-500">发布新单篇、新连载章节及修订正文均立即公开展示，无需等待审稿队列。</p>
      </div>
      <div class="rounded-2xl border border-paper-300/80 bg-white p-4">
        <div class="font-semibold text-ink-900">2. 专属金色身份徽章</div>
        <p class="mt-1 leading-relaxed text-ink-500">作品卡片、个人主页与读者评论区将展示专属「特约作者」认证标识。</p>
      </div>
      <div class="rounded-2xl border border-paper-300/80 bg-white p-4">
        <div class="font-semibold text-ink-900">3. 审批结果实时通知</div>
        <p class="mt-1 leading-relaxed text-ink-500">超级管理员处理后，系统会自动升级你的账号身份并发送结果通知。</p>
      </div>
    </section>

    <div v-if="loading" class="rounded-2xl border border-paper-300/80 bg-white py-12 text-center text-sm text-ink-400">
      加载申请状态中...
    </div>

    <template v-else>
      <!-- Already Featured / Editor / Admin -->
      <section
        v-if="data.role !== 'author'"
        class="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-6 text-center"
      >
        <div class="font-serif text-lg font-semibold text-emerald-900">你当前已具备免审核直出权益</div>
        <p class="mt-1.5 text-xs text-emerald-800">
          当前身份为「{{ roleMeta(data.role)?.label }}」，发布与修改作品均可直接上线，无需再提交申请。
        </p>
        <NuxtLink
          to="/studio"
          class="mt-4 inline-flex rounded-xl bg-ink-900 px-5 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700"
        >
          返回创作工作台
        </NuxtLink>
      </section>

      <!-- Pending Application Notice -->
      <section
        v-else-if="data.has_pending"
        class="rounded-2xl border border-amber-200 bg-amber-50/70 p-5 text-xs text-amber-900"
      >
        <div class="text-sm font-semibold">你的特约作者申请正在审批中</div>
        <p class="mt-1 leading-relaxed">
          超级管理员已收到你的申请，审批通过后你的身份将自动升级为「特约作者」，无需重复提交。
        </p>
      </section>

      <!-- Application Form -->
      <form
        v-else
        class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6"
        @submit.prevent="submitApplication"
      >
        <div>
          <h2 class="text-sm font-semibold text-ink-900">填写特约作者申请</h2>
          <p class="mt-0.5 text-xs text-ink-400">介绍一下你的写作风格、连载计划或过往作品，并可勾选站内代表作辅助审核</p>
        </div>

        <div>
          <div class="mb-1 flex items-center justify-between text-xs">
            <label class="font-medium text-ink-700">申请说明 / 创作自荐（必填，至少 10 字）</label>
            <span class="text-[11px] text-ink-400">{{ reason.length }} / 1500</span>
          </div>
          <textarea
            v-model="reason"
            rows="5"
            required
            minlength="10"
            maxlength="1500"
            placeholder="例如：擅长写都市短篇与悬疑连载，目前已在本站稳定更新，计划每周更新三章，希望能获得免审直出权限..."
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm leading-relaxed focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div v-if="data.published_works.length">
          <div class="mb-1.5 flex items-center justify-between text-xs">
            <label class="font-medium text-ink-700">勾选代表作（选填，最多 5 部）</label>
            <span class="text-[11px] text-ink-400">已选 {{ selectedWorkIds.length }} / 5</span>
          </div>
          <div class="grid gap-2 sm:grid-cols-2">
            <label
              v-for="w in data.published_works"
              :key="w.id"
              class="flex cursor-pointer items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs transition"
              :class="
                selectedWorkIds.includes(w.id)
                  ? 'border-ink-900 bg-paper-50 text-ink-900'
                  : 'border-paper-200 bg-white text-ink-600 hover:border-paper-300'
              "
            >
              <span class="flex min-w-0 items-center gap-2">
                <input
                  type="checkbox"
                  :checked="selectedWorkIds.includes(w.id)"
                  :disabled="!selectedWorkIds.includes(w.id) && selectedWorkIds.length >= 5"
                  class="h-3.5 w-3.5 accent-ink-900"
                  @change="toggleSampleWork(w.id)"
                />
                <span class="truncate font-medium">《{{ w.title }}》</span>
              </span>
              <span class="shrink-0 text-[11px] text-ink-400">{{ formatWords(w.word_count) }}</span>
            </label>
          </div>
        </div>

        <div class="flex justify-end pt-1">
          <button
            type="submit"
            :disabled="submitting || reason.trim().length < 10"
            class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
          >
            {{ submitting ? '提交中...' : '提交特约作者申请' }}
          </button>
        </div>
      </form>

      <!-- Application History -->
      <section v-if="data.applications.length" class="rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <h2 class="mb-3 text-sm font-semibold text-ink-900">我的申请记录</h2>
        <div class="divide-y divide-paper-200 text-xs">
          <div v-for="app in data.applications" :key="app.id" class="space-y-2 py-3.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span
                class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium"
                :class="appStatusBadge(app.status).cls"
              >
                {{ appStatusBadge(app.status).label }}
              </span>
              <span class="text-ink-400">提交于 {{ formatDate(app.created_at) }}</span>
            </div>
            <p class="whitespace-pre-wrap leading-relaxed text-ink-700">{{ app.reason }}</p>
            <div v-if="app.sample_works?.length" class="flex flex-wrap gap-1.5">
              <NuxtLink
                v-for="sw in app.sample_works"
                :key="sw.id"
                :to="sw.work_type === 'collection' ? `/collections/${sw.id}` : `/singles/${sw.id}`"
                class="rounded-full bg-paper-200/80 px-2.5 py-0.5 text-[11px] text-ink-700 hover:bg-ink-900 hover:text-paper-50"
              >
                代表作：《{{ sw.title }}》
              </NuxtLink>
            </div>
            <div
              v-if="app.review_note"
              class="rounded-xl border border-paper-200 bg-paper-50 px-3 py-2 text-xs text-ink-600"
            >
              <strong>审批反馈：</strong>{{ app.review_note }}
              <span v-if="app.reviewed_at" class="ml-2 text-[11px] text-ink-400">({{ formatDate(app.reviewed_at) }})</span>
            </div>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import type { UserRole } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

const { roleMeta, fetchMe } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const loading = ref(true)
const submitting = ref(false)
const reason = ref('')
const selectedWorkIds = ref<number[]>([])

const data = reactive<{
  role: UserRole
  can_apply: boolean
  has_pending: boolean
  published_works: Array<{ id: number; title: string; work_type: string; word_count: number }>
  applications: Array<{
    id: number
    reason: string
    sample_works: Array<{ id: number; title: string; work_type: string; word_count: number }>
    status: string
    review_note: string | null
    created_at: string
    reviewed_at: string | null
  }>
}>({
  role: 'author',
  can_apply: false,
  has_pending: false,
  published_works: [],
  applications: [],
})

function appStatusBadge(st: string) {
  if (st === 'approved') return { label: '已通过', cls: 'border-emerald-200 bg-emerald-50 text-emerald-700' }
  if (st === 'rejected') return { label: '未通过（可重新申请）', cls: 'border-rose-200 bg-rose-50 text-rose-700' }
  return { label: '审批中', cls: 'border-amber-200 bg-amber-50 text-amber-800' }
}

function toggleSampleWork(id: number) {
  const idx = selectedWorkIds.value.indexOf(id)
  if (idx >= 0) selectedWorkIds.value.splice(idx, 1)
  else if (selectedWorkIds.value.length < 5) selectedWorkIds.value.push(id)
}

async function load() {
  loading.value = true
  try {
    await fetchMe(true)
    const res = await request<any>('/studio/featured-application')
    data.role = res.role
    data.can_apply = Boolean(res.can_apply)
    data.has_pending = Boolean(res.has_pending)
    data.published_works = res.published_works || []
    data.applications = res.applications || []
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}

async function submitApplication() {
  if (reason.value.trim().length < 10) {
    toast.error('申请说明至少填写 10 个字')
    return
  }
  submitting.value = true
  try {
    const res = await request<{ message: string }>('/studio/featured-application', {
      method: 'POST',
      body: {
        reason: reason.value.trim(),
        sample_work_ids: selectedWorkIds.value,
      },
    })
    reason.value = ''
    selectedWorkIds.value = []
    toast.success(res.message)
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err, '提交失败'))
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>
