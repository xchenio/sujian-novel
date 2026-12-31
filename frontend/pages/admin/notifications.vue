<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">邮件与通知</h1>
      <p class="mt-1 text-xs text-ink-500">配置待审稿件的邮件提醒策略与站点 SMTP 发信服务器</p>
    </div>

    <form v-if="loaded" class="space-y-5" @submit.prevent="save(false)">
      <!-- Pending Review Email Notifications -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="text-sm font-semibold text-ink-900">待审稿件邮件提醒</h2>
            <p class="mt-0.5 text-xs text-ink-400">
              当有作者提交新稿件或修订稿进入待审核队列时，自动向勾选的审稿接收人发送提醒邮件
            </p>
          </div>
          <label class="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs font-medium text-ink-800">
            <input v-model="reviewNotify.enabled" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>{{ reviewNotify.enabled ? '已开启通知' : '未开启通知' }}</span>
          </label>
        </div>

        <div class="space-y-3 border-t border-paper-200 pt-4 text-sm">
          <!-- Option 1: Super Admin manual email -->
          <div class="rounded-xl border border-paper-200 bg-paper-50/60 p-3.5">
            <label class="flex cursor-pointer items-center gap-2.5 font-medium text-ink-900">
              <input v-model="reviewNotify.notify_super_admin" type="checkbox" class="h-4 w-4 accent-ink-900" />
              <span>发送给超级管理员</span>
            </label>
            <div v-if="reviewNotify.notify_super_admin" class="mt-2.5 pl-6">
              <label class="mb-1 block text-xs text-ink-500">超级管理员接收邮箱（请手动填写，支持逗号分隔多个邮箱）</label>
              <input
                v-model="reviewNotify.super_admin_email"
                type="text"
                placeholder="例如：admin_notice@example.com"
                class="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
              />
            </div>
          </div>

          <!-- Option 2: All Editors -->
          <div class="rounded-xl border border-paper-200 bg-paper-50/60 p-3.5">
            <label class="flex cursor-pointer items-center justify-between gap-2.5 font-medium text-ink-900">
              <span class="flex items-center gap-2.5">
                <input v-model="reviewNotify.notify_all_editors" type="checkbox" class="h-4 w-4 accent-ink-900" />
                <span>发送给全部「编辑」身份用户</span>
              </span>
              <span class="text-xs font-normal text-ink-400">当前共 {{ editorCount }} 位启用中的编辑</span>
            </label>
          </div>

          <!-- Option 3: Selected Specific Reviewers (Editors & Super Admins ONLY) -->
          <div class="rounded-xl border border-paper-200 bg-paper-50/60 p-3.5">
            <label class="flex cursor-pointer items-center justify-between gap-2.5 font-medium text-ink-900">
              <span class="flex items-center gap-2.5">
                <input v-model="reviewNotify.notify_selected_users" type="checkbox" class="h-4 w-4 accent-ink-900" />
                <span>发送给指定审稿人（仅展示编辑与超级管理员）</span>
              </span>
              <span class="text-xs font-normal text-ink-500">已选 {{ selectedValidCount }} 人</span>
            </label>

            <div v-if="reviewNotify.notify_selected_users" class="mt-3 space-y-2.5 pl-6">
              <input
                v-model="userSearch"
                type="search"
                placeholder="按昵称或邮箱筛选编辑 / 超级管理员..."
                class="w-full rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs focus:border-ink-900 focus:outline-none"
              />
              <div
                v-if="filteredReviewers.length"
                class="max-h-48 divide-y divide-paper-200 overflow-y-auto rounded-xl border border-paper-200 bg-white"
              >
                <label
                  v-for="u in filteredReviewers"
                  :key="u.id"
                  class="flex cursor-pointer items-center justify-between gap-2 px-3 py-2 text-xs hover:bg-paper-50"
                >
                  <span class="flex min-w-0 items-center gap-2">
                    <input
                      type="checkbox"
                      :checked="reviewNotify.selected_user_ids.includes(u.id)"
                      class="h-3.5 w-3.5 accent-ink-900"
                      @change="toggleSelectedUser(u.id)"
                    />
                    <span class="truncate font-medium text-ink-900">{{ u.nickname }}</span>
                    <span class="shrink-0 rounded-full border px-1.5 py-0.5 text-[10px]" :class="roleMeta(u.role)?.color">
                      {{ roleMeta(u.role)?.label }}
                    </span>
                  </span>
                  <span class="shrink-0 text-ink-400">{{ u.email }}</span>
                </label>
              </div>
              <div v-else class="rounded-xl border border-dashed border-paper-300 bg-white py-4 text-center text-xs text-ink-400">
                没有匹配的编辑或超级管理员账号
              </div>
            </div>
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 border-t border-paper-200 pt-3">
          <span class="text-xs text-ink-400">未配置 SMTP 时，测试邮件会打印在后端控制台日志中</span>
          <button
            type="button"
            :disabled="testingEmail"
            class="rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-1.5 text-xs font-medium text-ink-800 transition hover:border-ink-900 hover:bg-white disabled:opacity-50"
            @click="sendTestEmail"
          >
            {{ testingEmail ? '发送测试中...' : '保存并发送测试提醒邮件' }}
          </button>
        </div>
      </section>

      <!-- Author Review Result Notification -->
      <section class="space-y-3 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">作者审稿结果邮件通知</h2>
          <p class="mt-0.5 text-xs text-ink-400">
            编辑或超级管理员审核通过投稿后，自动向作者的注册邮箱发送过审上线通知
          </p>
        </div>
        <label class="flex cursor-pointer items-center justify-between rounded-xl border border-paper-200 bg-paper-50/60 px-4 py-3 text-sm">
          <span class="font-medium text-ink-900">文章审核通过时，向作者发送通知邮件</span>
          <input
            v-model="reviewNotify.notify_author_on_approve"
            type="checkbox"
            class="h-4 w-4 accent-ink-900"
          />
        </label>
      </section>

      <!-- Featured Author Application Notifications -->
      <section class="space-y-3 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">特约作者申请邮件通知</h2>
          <p class="mt-0.5 text-xs text-ink-400">
            有普通作者提交「特约作者」申请时，自动向超级管理员发信提醒（优先发至上方「超级管理员接收邮箱」，留空则发至站内超管账号邮箱）
          </p>
        </div>
        <div class="space-y-2.5 text-sm">
          <label class="flex cursor-pointer items-center justify-between rounded-xl border border-paper-200 bg-paper-50/60 px-4 py-3">
            <span class="font-medium text-ink-900">收到特约作者申请时，向超级管理员发送提醒邮件</span>
            <input
              v-model="reviewNotify.notify_super_admin_on_featured_apply"
              type="checkbox"
              class="h-4 w-4 accent-ink-900"
            />
          </label>
          <label class="flex cursor-pointer items-center justify-between rounded-xl border border-paper-200 bg-paper-50/60 px-4 py-3">
            <span class="font-medium text-ink-900">特约作者申请审批后，将结果邮件通知申请作者</span>
            <input
              v-model="reviewNotify.notify_applicant_on_featured_review"
              type="checkbox"
              class="h-4 w-4 accent-ink-900"
            />
          </label>
        </div>
      </section>

      <!-- SMTP Server Settings -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">SMTP 发信服务器</h2>
          <p class="mt-0.5 text-xs text-ink-400">同时用于邮箱注册验证码、找回密码以及上方待审稿件提醒邮件</p>
        </div>
        <div class="grid gap-3 sm:grid-cols-3">
          <input
            v-model="smtp.host"
            placeholder="SMTP 服务器，如 smtp.qq.com"
            class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
          <input
            v-model.number="smtp.port"
            type="number"
            placeholder="端口，如 465"
            class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
          <input
            v-model="smtp.from_email"
            placeholder="发件人邮箱"
            class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
          <input
            v-model="smtp.user"
            placeholder="SMTP 用户名"
            class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
          <input
            v-model="smtp.password"
            type="password"
            :placeholder="smtpPasswordSet ? '已设置密码（留空保持不变）' : 'SMTP 授权码 / 密码'"
            class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
          <label class="flex cursor-pointer items-center gap-2 px-2 text-xs text-ink-600">
            <input v-model="smtp.use_tls" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>启用 SSL/TLS</span>
          </label>
        </div>
      </section>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
        >
          {{ saving ? '保存中...' : '保存邮件与通知设置' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
import type { AdminUser } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { roleMeta } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const loaded = ref(false)
const saving = ref(false)
const testingEmail = ref(false)
const smtpPasswordSet = ref(false)
const allUsers = ref<AdminUser[]>([])
const userSearch = ref('')

const smtp = reactive({ host: '', port: 465, use_tls: true, user: '', password: '', from_email: '' })
const reviewNotify = reactive<{
  enabled: boolean
  notify_super_admin: boolean
  super_admin_email: string
  notify_all_editors: boolean
  notify_selected_users: boolean
  selected_user_ids: number[]
  notify_author_on_approve: boolean
  notify_super_admin_on_featured_apply: boolean
  notify_applicant_on_featured_review: boolean
}>({
  enabled: false,
  notify_super_admin: true,
  super_admin_email: '',
  notify_all_editors: false,
  notify_selected_users: false,
  selected_user_ids: [],
  notify_author_on_approve: true,
  notify_super_admin_on_featured_apply: true,
  notify_applicant_on_featured_review: true,
})

// Strictly editors & super_admins only
const eligibleReviewers = computed(() =>
  allUsers.value.filter(
    (u) => u.is_active && (u.role === 'editor' || u.role === 'super_admin'),
  ),
)

const editorCount = computed(() =>
  eligibleReviewers.value.filter((u) => u.role === 'editor').length,
)

const selectedValidCount = computed(() => {
  const validSet = new Set(eligibleReviewers.value.map((u) => u.id))
  return reviewNotify.selected_user_ids.filter((id) => validSet.has(id)).length
})

const filteredReviewers = computed(() => {
  const kw = userSearch.value.trim().toLowerCase()
  const weight: Record<string, number> = { editor: 0, super_admin: 1 }
  return [...eligibleReviewers.value]
    .filter((u) => !kw || u.nickname.toLowerCase().includes(kw) || u.email.toLowerCase().includes(kw))
    .sort((a, b) => (weight[a.role] ?? 9) - (weight[b.role] ?? 9))
})

function toggleSelectedUser(uid: number) {
  const idx = reviewNotify.selected_user_ids.indexOf(uid)
  if (idx >= 0) reviewNotify.selected_user_ids.splice(idx, 1)
  else reviewNotify.selected_user_ids.push(uid)
}

onMounted(async () => {
  try {
    const [cfg, usersRes] = await Promise.all([
      request<Record<string, any>>('/admin/settings'),
      request<{ items: AdminUser[] } | AdminUser[]>('/admin/users', { query: { page: 1, page_size: 200 } }),
    ])
    allUsers.value = Array.isArray(usersRes) ? usersRes : (usersRes.items || [])
    Object.assign(smtp, cfg.smtp || {})
    smtpPasswordSet.value = Boolean(cfg.smtp?.password_set)
    if (cfg.review_notifications) {
      reviewNotify.enabled = Boolean(cfg.review_notifications.enabled)
      reviewNotify.notify_super_admin = Boolean(cfg.review_notifications.notify_super_admin)
      reviewNotify.super_admin_email = String(cfg.review_notifications.super_admin_email || '')
      reviewNotify.notify_all_editors = Boolean(cfg.review_notifications.notify_all_editors)
      reviewNotify.notify_selected_users = Boolean(cfg.review_notifications.notify_selected_users)
      reviewNotify.selected_user_ids = Array.isArray(cfg.review_notifications.selected_user_ids)
        ? cfg.review_notifications.selected_user_ids.map((id: any) => Number(id))
        : []
      reviewNotify.notify_author_on_approve = Boolean(
        cfg.review_notifications.notify_author_on_approve ?? true,
      )
      reviewNotify.notify_super_admin_on_featured_apply = Boolean(
        cfg.review_notifications.notify_super_admin_on_featured_apply ?? true,
      )
      reviewNotify.notify_applicant_on_featured_review = Boolean(
        cfg.review_notifications.notify_applicant_on_featured_review ?? true,
      )
    }
    loaded.value = true
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
})

async function save(silent = false) {
  saving.value = true
  try {
    const validSet = new Set(eligibleReviewers.value.map((u) => u.id))
    const cleanSelectedIds = reviewNotify.selected_user_ids.filter((id) => validSet.has(id))
    await request('/admin/settings', {
      method: 'PUT',
      body: {
        smtp: { ...smtp },
        review_notifications: {
          enabled: reviewNotify.enabled,
          notify_super_admin: reviewNotify.notify_super_admin,
          super_admin_email: reviewNotify.super_admin_email.trim(),
          notify_all_editors: reviewNotify.notify_all_editors,
          notify_selected_users: reviewNotify.notify_selected_users,
          selected_user_ids: cleanSelectedIds,
          notify_author_on_approve: reviewNotify.notify_author_on_approve,
          notify_super_admin_on_featured_apply: reviewNotify.notify_super_admin_on_featured_apply,
          notify_applicant_on_featured_review: reviewNotify.notify_applicant_on_featured_review,
        },
      },
    })
    if (!silent) toast.success('邮件与通知设置已保存')
    smtp.password = ''
  } catch (err) {
    toast.error(extractErrorMessage(err))
    throw err
  } finally {
    saving.value = false
  }
}

async function sendTestEmail() {
  testingEmail.value = true
  try {
    await save(true)
    const res = await request<{ message: string; recipients: string[] }>('/admin/settings/test-review-email', {
      method: 'POST',
    })
    toast.success(`${res.message}（${res.recipients.join(', ')}）`)
  } catch (err) {
    toast.error(extractErrorMessage(err, '测试邮件发送失败'))
  } finally {
    testingEmail.value = false
  }
}
</script>
