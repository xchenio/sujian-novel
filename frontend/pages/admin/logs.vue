<template>
  <div class="mx-auto max-w-4xl space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">
          审计日志
          <span class="ml-1.5 text-sm font-normal text-ink-400">（共 {{ total }} 条）</span>
        </h1>
        <p class="mt-1 text-xs text-ink-500">追踪角色调整、审稿处理、推荐位变更、评论治理与站点配置修改记录</p>
      </div>
      <button
        class="rounded-xl border border-paper-300 bg-white px-3.5 py-1.5 text-xs font-medium text-ink-700 hover:border-ink-900"
        @click="load"
      >
        刷新记录
      </button>
    </div>

    <!-- Retention Policy & Manual Cleanup Bar -->
    <section class="flex flex-col gap-3 rounded-2xl border border-paper-300/80 bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
      <div class="flex flex-wrap items-center gap-2 text-xs">
        <span class="font-medium text-ink-700">自动留存策略：</span>
        <select
          v-model.number="retentionDays"
          class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1.5 text-xs text-ink-800 focus:border-ink-900 focus:bg-white focus:outline-none"
        >
          <option :value="0">永久保存（不自动删除）</option>
          <option :value="30">自动保留最近 30 天</option>
          <option :value="90">自动保留最近 90 天</option>
          <option :value="180">自动保留最近 180 天</option>
          <option :value="365">自动保留最近 365 天</option>
        </select>
        <button
          type="button"
          :disabled="savingRetention"
          class="rounded-lg bg-ink-900 px-3 py-1.5 text-xs font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
          @click="saveRetention"
        >
          {{ savingRetention ? '保存中...' : '应用策略' }}
        </button>
      </div>

      <div class="flex flex-wrap items-center gap-2 text-xs">
        <select
          v-model.number="cleanupDays"
          class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1.5 text-xs text-ink-700 focus:border-ink-900 focus:outline-none"
        >
          <option :value="30">清理 30 天前</option>
          <option :value="90">清理 90 天前</option>
          <option :value="180">清理 180 天前</option>
          <option :value="365">清理 1 年前</option>
        </select>
        <button
          type="button"
          class="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
          @click="confirmCleanupOpen = true"
        >
          立即清理
        </button>
      </div>
    </section>

    <!-- Search & Action Filter -->
    <form class="flex flex-col gap-2.5 sm:flex-row" @submit.prevent="onSearch">
      <input
        v-model="keyword"
        type="search"
        placeholder="搜索操作人昵称、邮箱、IP 或目标类型..."
        class="flex-1 rounded-xl border border-paper-300 bg-white px-3.5 py-2 text-xs focus:border-ink-900 focus:outline-none"
      />
      <select
        v-model="actionFilter"
        class="rounded-xl border border-paper-300 bg-white px-3 py-2 text-xs text-ink-700 focus:border-ink-900 focus:outline-none"
        @change="onSearch"
      >
        <option value="">全部操作类型</option>
        <option v-for="(label, key) in ACTION_MAP" :key="key" :value="key">{{ label }}</option>
      </select>
      <button
        type="submit"
        class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700"
      >
        筛选
      </button>
    </form>

    <!-- Logs List -->
    <div class="rounded-2xl border border-paper-300/80 bg-white p-5">
      <div v-if="loading" class="py-12 text-center text-sm text-ink-400">加载日志中...</div>
      <div v-else-if="logs.length" class="divide-y divide-paper-200 text-xs">
        <div
          v-for="l in logs"
          :key="l.id"
          class="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center"
        >
          <div class="min-w-0 space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-medium text-ink-900">{{ l.actor?.nickname || '系统' }}</span>
              <span class="rounded-full bg-paper-200 px-2 py-0.5 text-[11px] font-medium text-ink-700">
                {{ actionLabel(l.action) }}
              </span>
              <span class="text-ink-500">
                {{ l.target_type }}<template v-if="l.target_id"> #{{ l.target_id }}</template>
              </span>
            </div>
            <div v-if="l.detail" class="break-all font-mono text-[11px] text-ink-400">
              {{ JSON.stringify(l.detail) }}
            </div>
          </div>
          <div class="shrink-0 text-right text-ink-400">
            <div>{{ formatDate(l.created_at) }}</div>
            <div v-if="l.ip_address" class="font-mono text-[10px] opacity-75">{{ l.ip_address }}</div>
          </div>
        </div>
      </div>
      <p v-else class="py-12 text-center text-sm text-ink-400">暂无符合条件的管理操作日志</p>

      <div v-if="total > pageSize" class="mt-4 border-t border-paper-200 pt-4">
        <NumberPagination
          :page="page"
          :page-size="pageSize"
          :total="total"
          @update:page="onPageChange"
        />
      </div>
    </div>

    <!-- Manual Cleanup Confirmation Modal -->
    <Teleport to="body">
      <div
        v-if="confirmCleanupOpen"
        class="fixed inset-0 z-[90] flex items-center justify-center bg-black/45 px-4 backdrop-blur-[2px]"
        @click.self="confirmCleanupOpen = false"
      >
        <div class="w-full max-w-sm rounded-2xl border border-paper-200 bg-white p-5 text-ink-900 shadow-2xl">
          <h3 class="text-base font-semibold">确认清理历史审计日志？</h3>
          <p class="mt-1.5 text-xs leading-relaxed text-ink-500">
            将永久删除 <strong>{{ cleanupDays }} 天前</strong> 的全部审计日志记录，删除后无法恢复。
          </p>
          <div class="mt-5 flex justify-end gap-2.5">
            <button
              type="button"
              :disabled="cleaning"
              class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-700 hover:bg-paper-100"
              @click="confirmCleanupOpen = false"
            >
              取消
            </button>
            <button
              type="button"
              :disabled="cleaning"
              class="rounded-xl bg-rose-600 px-4 py-2 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
              @click="runCleanup"
            >
              {{ cleaning ? '清理中...' : '确认清理' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import type { AuditLogItem } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { request, extractErrorMessage } = useApi()
const toast = useToast()

const logs = ref<AuditLogItem[]>([])
const loading = ref(true)
const page = ref(1)
const pageSize = 20
const total = ref(0)
const keyword = ref('')
const actionFilter = ref('')

const retentionDays = ref(0)
const savingRetention = ref(false)
const cleanupDays = ref(90)
const confirmCleanupOpen = ref(false)
const cleaning = ref(false)

const ACTION_MAP: Record<string, string> = {
  change_user_role: '修改用户身份',
  toggle_user_status: '切换账号状态',
  adjust_work_metrics: '调整浏览/点赞',
  adjust_work_meta: '调整作品作者/发布时间',
  feature_work: '调整首页精选',
  review_featured_application_approve: '通过特约作者申请',
  review_featured_application_reject: '拒绝特约作者申请',
  review_work_approve: '审稿通过作品',
  review_work_reject: '退回作品修改',
  review_work_unpublish: '下架作品',
  review_chapter_approve: '审稿通过章节',
  review_chapter_reject: '退回章节修改',
  review_chapter_unpublish: '下架章节',
  delete_comment: '删除评论',
  moderate_comment_approve: '放行待审评论',
  moderate_comment_reject: '拦截待审评论',
  create_category: '新增分类',
  delete_category: '删除分类',
  update_site_settings: '修改站点设置',
  sync_qiniu_uploads: '同步图片至七牛云',
  update_backup_config: '修改备份策略',
  run_manual_backup: '手动执行整站备份',
  delete_backup: '删除历史备份',
  update_audit_retention: '调整日志保留策略',
  cleanup_audit_logs: '清理历史日志',
}

function actionLabel(action: string) {
  return ACTION_MAP[action] || action
}

async function load() {
  loading.value = true
  try {
    const query: Record<string, any> = { page: page.value, page_size: pageSize }
    if (actionFilter.value) query.action = actionFilter.value
    if (keyword.value.trim()) query.q = keyword.value.trim()
    const res = await request<{
      items: AuditLogItem[]
      total: number
      page: number
      page_size: number
      retention_days: number
    }>('/admin/audit-logs', { query })
    logs.value = res.items || []
    total.value = Number(res.total || 0)
    retentionDays.value = Number(res.retention_days || 0)
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}

function onSearch() {
  page.value = 1
  load()
}

function onPageChange(nextPage: number) {
  page.value = nextPage
  load()
}

async function saveRetention() {
  savingRetention.value = true
  try {
    const res = await request<{ message: string; retention_days: number }>('/admin/audit-logs/retention', {
      method: 'PUT',
      body: { retention_days: retentionDays.value },
    })
    retentionDays.value = res.retention_days
    toast.success(res.message)
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err, '保存策略失败'))
  } finally {
    savingRetention.value = false
  }
}

async function runCleanup() {
  cleaning.value = true
  try {
    const res = await request<{ message: string; deleted: number }>('/admin/audit-logs/cleanup', {
      method: 'POST',
      body: { older_than_days: cleanupDays.value },
    })
    confirmCleanupOpen.value = false
    toast.success(res.message)
    page.value = 1
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err, '清理失败'))
  } finally {
    cleaning.value = false
  }
}

onMounted(load)
</script>
