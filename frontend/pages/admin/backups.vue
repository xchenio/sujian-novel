<template>
  <div class="mx-auto max-w-4xl space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">数据备份（本机 & 七牛云）</h1>
        <p class="mt-1 text-xs text-ink-500">
          可选的一键与定时整站备份（数据库 + 上传图片打包为 .tar.gz），支持备份到本机、七牛云或双份容灾，并按份数自动循环清理
        </p>
      </div>
      <button
        type="button"
        :disabled="running"
        class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        @click="runBackupNow"
      >
        {{ running ? '正在打包备份...' : '立即备份一次' }}
      </button>
    </div>

    <!-- Runtime Status Summary -->
    <section v-if="loaded" class="grid gap-3 sm:grid-cols-3 text-xs">
      <div class="rounded-2xl border border-paper-300/80 bg-white p-4">
        <div class="text-[11px] text-ink-400">数据库备份方式</div>
        <div class="mt-1 font-semibold text-ink-900">
          {{ runtime.db_engine === 'postgresql' ? (runtime.pg_dump_available ? 'PostgreSQL (pg_dump)' : 'PostgreSQL (逻辑导出)') : 'SQLite 在线热备份' }}
        </div>
        <div class="mt-1 text-[11px] text-ink-400">本机目录：{{ runtime.backup_dir }}</div>
      </div>

      <div class="rounded-2xl border border-paper-300/80 bg-white p-4">
        <div class="text-[11px] text-ink-400">定时备份状态</div>
        <div class="mt-1 font-semibold" :class="form.enabled ? 'text-emerald-700' : 'text-ink-600'">
          {{ form.enabled ? '已开启自动备份' : '未开启（仅手动备份）' }}
        </div>
        <div class="mt-1 text-[11px] text-ink-400">
          {{ form.enabled ? scheduleSummary : '勾选下方开关后按计划自动执行' }}
        </div>
      </div>

      <div class="rounded-2xl border border-paper-300/80 bg-white p-4">
        <div class="text-[11px] text-ink-400">最近一次备份</div>
        <div class="mt-1 font-semibold text-ink-900">
          {{ lastRunAt ? formatDate(lastRunAt) : '尚未执行过备份' }}
        </div>
        <div class="mt-1 truncate text-[11px]" :class="lastStatus === 'partial' ? 'text-amber-700' : 'text-ink-400'">
          {{ lastMessage || '点击右上角按钮可立即生成完整备份包' }}
        </div>
      </div>
    </section>

    <!-- Backup Configuration Form -->
    <form v-if="loaded" class="space-y-5 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6" @submit.prevent="saveConfig">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-paper-200 pb-4">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">备份策略与存储位置</h2>
          <p class="mt-0.5 text-xs text-ink-400">可随时开关自动备份、设定执行时间、备份目标和最多保留份数</p>
        </div>
        <label
          class="inline-flex cursor-pointer items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-medium transition"
          :class="
            form.enabled
              ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
              : 'border-paper-300 bg-paper-50 text-ink-700'
          "
        >
          <input v-model="form.enabled" type="checkbox" class="h-4 w-4 accent-ink-900" />
          <span>{{ form.enabled ? '已开启定时自动备份' : '定时自动备份已关闭' }}</span>
        </label>
      </div>

      <!-- Target Selector -->
      <div class="space-y-2">
        <div class="text-xs font-medium text-ink-700">备份保存目标</div>
        <div class="grid gap-3 sm:grid-cols-3">
          <button
            v-for="opt in targetOptions"
            :key="opt.value"
            type="button"
            class="rounded-xl border p-3.5 text-left transition"
            :class="
              form.target === opt.value
                ? 'border-ink-900 bg-paper-50 ring-1 ring-ink-900'
                : 'border-paper-200 bg-white hover:border-paper-300'
            "
            @click="form.target = opt.value"
          >
            <div class="text-xs font-semibold text-ink-900">{{ opt.label }}</div>
            <p class="mt-1 text-[11px] leading-relaxed text-ink-500">{{ opt.desc }}</p>
          </button>
        </div>
      </div>

      <!-- Schedule & Retention -->
      <div class="grid gap-4 sm:grid-cols-3">
        <div>
          <label class="mb-1 block text-xs text-ink-600">自动备份周期</label>
          <select
            v-model="form.schedule_frequency"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          >
            <option value="daily">每天定时</option>
            <option value="weekly">每周定时</option>
            <option value="interval_hours">每隔 N 小时</option>
          </select>
        </div>

        <div v-if="form.schedule_frequency === 'interval_hours'">
          <label class="mb-1 block text-xs text-ink-600">间隔小时数（1–168）</label>
          <input
            v-model.number="form.interval_hours"
            type="number"
            min="1"
            max="168"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <template v-else>
          <div>
            <label class="mb-1 block text-xs text-ink-600">执行时间（北京时间）</label>
            <input
              v-model="form.schedule_time"
              type="time"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div v-if="form.schedule_frequency === 'weekly'">
            <label class="mb-1 block text-xs text-ink-600">每周执行日</label>
            <select
              v-model.number="form.schedule_weekday"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            >
              <option :value="0">每周一</option>
              <option :value="1">每周二</option>
              <option :value="2">每周三</option>
              <option :value="3">每周四</option>
              <option :value="4">每周五</option>
              <option :value="5">每周六</option>
              <option :value="6">每周日</option>
            </select>
          </div>
        </template>

        <div>
          <label class="mb-1 block text-xs text-ink-600">最多保留份数（1–100，超出自动删最旧）</label>
          <input
            v-model.number="form.retention_count"
            type="number"
            min="1"
            max="100"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-paper-200 bg-paper-50/60 px-3.5 py-2.5 text-xs text-ink-800">
        <input v-model="form.include_uploads" type="checkbox" class="h-4 w-4 accent-ink-900" />
        <span>同时打包本地上传图片目录（封面、头像与站点图标）</span>
      </label>

      <!-- Qiniu Backup Options -->
      <div
        v-if="form.target === 'qiniu' || form.target === 'both'"
        class="space-y-3 rounded-xl border border-paper-200 bg-paper-50/70 p-4 text-xs"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="font-semibold text-ink-900">七牛云 Kodo 备份设置（复用「存储与图床」中的 AK / SK 与区域）</span>
          <NuxtLink to="/admin/storage" class="text-[11px] font-medium text-accent-700 underline underline-offset-2">
            {{ runtime.qiniu_creds_ready ? '查看密钥配置 →' : '请先去配置七牛云 AK/SK →' }}
          </NuxtLink>
        </div>

        <div class="grid gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">专用备份空间名（强烈推荐填七牛云「私有空间」）</label>
            <input
              v-model="form.qiniu_backup_bucket"
              type="text"
              :placeholder="runtime.qiniu_default_bucket ? `留空则使用图床空间：${runtime.qiniu_default_bucket}` : '例如：sujian-backups-private'"
              class="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 font-mono text-xs focus:border-ink-900 focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">七牛云备份目录前缀</label>
            <input
              v-model="form.qiniu_prefix"
              type="text"
              placeholder="backups/sujian"
              class="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 font-mono text-xs focus:border-ink-900 focus:outline-none"
            />
          </div>
        </div>

        <div
          v-if="!form.qiniu_backup_bucket.trim()"
          class="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] leading-relaxed text-amber-900"
        >
          安全提示：数据库备份包含用户邮箱与站点配置，强烈建议在七牛云控制台新建一个<strong>「私有空间」</strong>填入上方专用空间名，避免与公开图床混用。
        </div>
      </div>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ saving ? '保存中...' : '保存备份策略' }}
        </button>
      </div>
    </form>

    <!-- Backup History -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
      <div class="mb-4 flex items-center justify-between">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">历史备份记录（共 {{ history.length }} 份）</h2>
          <p class="mt-0.5 text-xs text-ink-400">保留份数超出设定时会自动删除最旧备份（含本机与七牛云同步清理）</p>
        </div>
        <button
          type="button"
          class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs text-ink-700 hover:border-ink-900"
          @click="load"
        >
          刷新列表
        </button>
      </div>

      <div v-if="history.length" class="divide-y divide-paper-200 text-xs">
        <div
          v-for="item in history"
          :key="item.filename"
          class="flex flex-col justify-between gap-3 py-3.5 sm:flex-row sm:items-center"
        >
          <div class="min-w-0 space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="truncate font-mono font-medium text-ink-900">{{ item.filename }}</span>
              <span
                class="rounded-full px-2 py-0.5 text-[10px] font-medium"
                :class="item.trigger === 'scheduled' ? 'bg-sky-50 text-sky-700' : 'bg-paper-200 text-ink-700'"
              >
                {{ item.trigger === 'scheduled' ? '定时自动' : '手动备份' }}
              </span>
              <span v-if="item.local_exists" class="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700">
                本机已存
              </span>
              <span v-if="item.qiniu_uploaded" class="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                七牛云已存
              </span>
            </div>
            <div class="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-ink-500">
              <span>大小：{{ formatSize(item.size_bytes) }}</span>
              <span>·</span>
              <span>{{ item.db_engine.toUpperCase() }} ({{ item.db_dump_format }})</span>
              <span v-if="item.include_uploads">· 含 {{ item.uploads_count }} 个附件</span>
              <span>· {{ formatDate(item.created_at) }}</span>
            </div>
            <div v-if="item.status === 'partial' && item.note" class="text-[11px] text-amber-700">
              {{ item.note }}
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-2">
            <a
              v-if="item.local_exists"
              :href="`/api/v1/admin/backups/${encodeURIComponent(item.filename)}/download`"
              class="rounded-lg border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs font-medium text-ink-800 transition hover:border-ink-900 hover:bg-white"
            >
              下载
            </a>
            <button
              type="button"
              :disabled="deletingFilename === item.filename"
              class="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 transition hover:bg-rose-100 disabled:opacity-50"
              @click="pendingDelete = item.filename"
            >
              删除
            </button>
          </div>
        </div>
      </div>

      <p v-else class="py-10 text-center text-sm text-ink-400">
        还没有备份记录，点击右上角「立即备份一次」即可生成首份完整备份包
      </p>
    </section>

    <!-- Delete Confirmation Modal -->
    <Teleport to="body">
      <div
        v-if="pendingDelete"
        class="fixed inset-0 z-[90] flex items-center justify-center bg-black/45 px-4 backdrop-blur-[2px]"
        @click.self="pendingDelete = null"
      >
        <div class="w-full max-w-sm rounded-2xl border border-paper-200 bg-white p-5 text-ink-900 shadow-2xl">
          <h3 class="text-base font-semibold">确认删除这份备份？</h3>
          <p class="mt-1.5 break-all font-mono text-xs text-ink-600">{{ pendingDelete }}</p>
          <p class="mt-1 text-xs text-ink-500">将同步删除本机文件及七牛云对应备份对象（如有），不可恢复。</p>
          <div class="mt-5 flex justify-end gap-2.5">
            <button
              type="button"
              class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-700 hover:bg-paper-100"
              @click="pendingDelete = null"
            >
              取消
            </button>
            <button
              type="button"
              :disabled="Boolean(deletingFilename)"
              class="rounded-xl bg-rose-600 px-4 py-2 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
              @click="confirmDelete"
            >
              {{ deletingFilename ? '删除中...' : '确认删除' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
definePageMeta({ layout: 'dashboard', middleware: 'admin' })

interface BackupRecord {
  filename: string
  created_at: string
  trigger: 'manual' | 'scheduled'
  size_bytes: number
  db_engine: string
  db_dump_format: string
  include_uploads: boolean
  uploads_count: number
  local_saved: boolean
  local_exists: boolean
  qiniu_uploaded: boolean
  qiniu_bucket: string
  qiniu_key: string
  status: string
  note: string
}

const { request, extractErrorMessage } = useApi()
const toast = useToast()

const loaded = ref(false)
const saving = ref(false)
const running = ref(false)
const deletingFilename = ref<string | null>(null)
const pendingDelete = ref<string | null>(null)

const history = ref<BackupRecord[]>([])
const lastRunAt = ref<string | null>(null)
const lastStatus = ref<string | null>(null)
const lastMessage = ref('')

const runtime = reactive({
  db_engine: 'sqlite',
  pg_dump_available: false,
  backup_dir: './backups',
  qiniu_creds_ready: false,
  qiniu_default_bucket: '',
})

const form = reactive({
  enabled: false,
  target: 'local' as 'local' | 'qiniu' | 'both',
  schedule_frequency: 'daily' as 'daily' | 'weekly' | 'interval_hours',
  schedule_time: '03:00',
  schedule_weekday: 0,
  interval_hours: 24,
  include_uploads: true,
  retention_count: 7,
  qiniu_backup_bucket: '',
  qiniu_prefix: 'backups/sujian',
})

const targetOptions: Array<{ value: 'local' | 'qiniu' | 'both'; label: string; desc: string }> = [
  {
    value: 'local',
    label: '仅备份到本机',
    desc: '保存在服务器本地备份目录，支持随时在后台一键下载 .tar.gz。',
  },
  {
    value: 'qiniu',
    label: '仅备份到七牛云',
    desc: '上传至七牛云 Kodo 异地保存，节省服务器磁盘空间（上传失败自动兜底本机）。',
  },
  {
    value: 'both',
    label: '本机 + 七牛云双份',
    desc: '本地留档方便秒下，同时同步异地七牛云防服务器硬盘故障（最稳妥）。',
  },
]

const WEEKDAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const scheduleSummary = computed(() => {
  if (form.schedule_frequency === 'interval_hours') {
    return `每隔 ${form.interval_hours} 小时自动备份 · 保留 ${form.retention_count} 份`
  }
  if (form.schedule_frequency === 'weekly') {
    return `每${WEEKDAYS[form.schedule_weekday] || '周一'} ${form.schedule_time} · 保留 ${form.retention_count} 份`
  }
  return `每天 ${form.schedule_time}（北京时间）· 保留 ${form.retention_count} 份`
})

function formatSize(bytes: number): string {
  if (!bytes || bytes < 1024) return `${bytes || 0} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

async function load() {
  try {
    const res = await request<{ config: Record<string, any>; history: BackupRecord[]; runtime: Record<string, any> }>(
      '/admin/backups',
    )
    const c = res.config || {}
    form.enabled = Boolean(c.enabled ?? false)
    form.target = c.target || 'local'
    form.schedule_frequency = c.schedule_frequency || 'daily'
    form.schedule_time = c.schedule_time || '03:00'
    form.schedule_weekday = Number(c.schedule_weekday ?? 0)
    form.interval_hours = Number(c.interval_hours ?? 24)
    form.include_uploads = Boolean(c.include_uploads ?? true)
    form.retention_count = Number(c.retention_count ?? 7)
    form.qiniu_backup_bucket = c.qiniu_backup_bucket || ''
    form.qiniu_prefix = c.qiniu_prefix || 'backups/sujian'

    lastRunAt.value = c.last_run_at || null
    lastStatus.value = c.last_status || null
    lastMessage.value = c.last_message || ''

    history.value = res.history || []
    Object.assign(runtime, res.runtime || {})
    loaded.value = true
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function saveConfig() {
  saving.value = true
  try {
    const res = await request<{ message: string }>('/admin/backups/config', {
      method: 'PUT',
      body: { ...form },
    })
    toast.success(res.message)
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err, '保存备份策略失败'))
  } finally {
    saving.value = false
  }
}

async function runBackupNow() {
  running.value = true
  try {
    const res = await request<{ message: string; record: BackupRecord }>('/admin/backups/run', {
      method: 'POST',
    })
    if (res.record?.status === 'partial') {
      toast.info(res.record.note || '备份已部分完成')
    } else {
      toast.success(res.message)
    }
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err, '备份执行失败'))
  } finally {
    running.value = false
  }
}

async function confirmDelete() {
  if (!pendingDelete.value) return
  const fn = pendingDelete.value
  deletingFilename.value = fn
  try {
    await request(`/admin/backups/${encodeURIComponent(fn)}`, { method: 'DELETE' })
    pendingDelete.value = null
    toast.success('备份已删除')
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err, '删除失败'))
  } finally {
    deletingFilename.value = null
  }
}

onMounted(load)
</script>
