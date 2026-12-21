<template>
  <div class="mx-auto max-w-4xl space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">审计日志</h1>
        <p class="mt-1 text-xs text-ink-500">追踪角色调整、审稿处理、推荐位变更、数据调整与站点配置修改记录</p>
      </div>
      <button
        class="rounded-xl border border-paper-300 bg-white px-3.5 py-1.5 text-xs font-medium text-ink-700 hover:border-ink-900"
        @click="load"
      >
        刷新记录
      </button>
    </div>

    <div class="rounded-2xl border border-paper-300/80 bg-white p-5">
      <div v-if="loading" class="py-12 text-center text-sm text-ink-400">加载日志中...</div>
      <div v-else-if="logs.length" class="divide-y divide-paper-200 text-xs">
        <div
          v-for="l in logs"
          :key="l.id"
          class="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center"
        >
          <div class="space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-medium text-ink-900">{{ l.actor?.nickname || '系统' }}</span>
              <span class="rounded-full bg-paper-200 px-2 py-0.5 text-[11px] font-medium text-ink-700">
                {{ actionLabel(l.action) }}
              </span>
              <span class="text-ink-500">
                {{ l.target_type }}<template v-if="l.target_id"> #{{ l.target_id }}</template>
              </span>
            </div>
            <div v-if="l.detail" class="font-mono text-[11px] text-ink-400">
              {{ JSON.stringify(l.detail) }}
            </div>
          </div>
          <div class="shrink-0 text-right text-ink-400">
            <div>{{ formatDate(l.created_at) }}</div>
            <div v-if="l.ip_address" class="text-[10px] opacity-70">{{ l.ip_address }}</div>
          </div>
        </div>
      </div>
      <p v-else class="py-12 text-center text-sm text-ink-400">暂无管理操作日志</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { AuditLogItem } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { request, extractErrorMessage } = useApi()
const toast = useToast()

const logs = ref<AuditLogItem[]>([])
const loading = ref(true)

const ACTION_MAP: Record<string, string> = {
  change_user_role: '修改用户身份',
  toggle_user_status: '切换账号状态',
  adjust_work_metrics: '调整浏览/点赞',
  feature_work: '调整首页精选',
  review_work_approve: '审稿通过作品',
  review_work_reject: '退回作品修改',
  review_work_unpublish: '下架作品',
  review_chapter_approve: '审稿通过章节',
  review_chapter_reject: '退回章节修改',
  review_chapter_unpublish: '下架章节',
  delete_comment: '删除评论',
  create_category: '新增分类',
  delete_category: '删除分类',
  update_site_settings: '修改站点设置',
}

function actionLabel(action: string) {
  return ACTION_MAP[action] || action
}

async function load() {
  loading.value = true
  try {
    logs.value = await request<AuditLogItem[]>('/admin/audit-logs', { query: { limit: 100 } })
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
