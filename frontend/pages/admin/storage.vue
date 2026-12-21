<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">存储与图床（七牛云 + 本地双存）</h1>
      <p class="mt-1 text-xs text-ink-500">
        通过七牛云 Kodo + CDN 加速全站封面与图标加载，同时始终在本地服务器保留完整副本，云端异常时自动无感回退本地
      </p>
    </div>

    <!-- Dual-Write & Failover Architecture Explainer -->
    <section class="rounded-2xl border border-paper-300/80 bg-white p-5">
      <div class="grid gap-3 sm:grid-cols-3 text-xs">
        <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3">
          <div class="font-semibold text-ink-900">1. 上传双写落盘</div>
          <p class="mt-1 leading-relaxed text-ink-500">
            所有图片压缩为 WebP 后先写本地磁盘，再同步推送七牛云；即使云端波动也不影响上传。
          </p>
        </div>
        <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3">
          <div class="font-semibold text-ink-900">2. 失效秒切本地</div>
          <p class="mt-1 leading-relaxed text-ink-500">
            前台优先走七牛云 CDN；若域名过期、欠费或单图缺失，自动切回本地图片并触发熔断保护。
          </p>
        </div>
        <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3">
          <div class="font-semibold text-ink-900">3. 随时切换零迁移</div>
          <p class="mt-1 leading-relaxed text-ink-500">
            数据库始终保存标准相对路径，更换域名或开关七牛云立即全站生效，历史图片支持一键同步。
          </p>
        </div>
      </div>
    </section>

    <form v-if="loaded" class="space-y-5" @submit.prevent="save(false)">
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-paper-200 pb-4">
          <div>
            <h2 class="text-sm font-semibold text-ink-900">七牛云 Kodo 对象存储配置</h2>
            <p class="mt-0.5 text-xs text-ink-400">请在七牛云控制台创建「公开读」空间并绑定已备案的 CDN 加速域名</p>
          </div>
          <label
            class="inline-flex cursor-pointer items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-medium transition"
            :class="
              form.qiniu_enabled
                ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
                : 'border-paper-300 bg-paper-50 text-ink-700'
            "
          >
            <input v-model="form.qiniu_enabled" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>{{ form.qiniu_enabled ? '已启用七牛云加速' : '仅使用本地存储' }}</span>
          </label>
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">AccessKey (AK)</label>
            <input
              v-model="form.qiniu_access_key"
              type="text"
              autocomplete="off"
              placeholder="七牛云个人中心 → 密钥管理获取"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 flex items-center justify-between text-xs text-ink-600">
              <span>SecretKey (SK)</span>
              <span v-if="secretKeySet" class="text-[11px] text-emerald-700">已安全保存，留空不修改</span>
            </label>
            <input
              v-model="form.qiniu_secret_key"
              type="password"
              autocomplete="new-password"
              :placeholder="secretKeySet ? '已保存，如需更换请输入新 SK' : '请输入 SecretKey'"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">存储空间名 (Bucket)</label>
            <input
              v-model="form.qiniu_bucket"
              type="text"
              placeholder="例如：sujian-media"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">存储区域 (Region)</label>
            <select
              v-model="form.qiniu_region"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            >
              <option value="z0">华东 - 浙江 (z0 · up.qiniup.com)</option>
              <option value="cn-east-2">华东 - 浙江2 (cn-east-2 · up-cn-east-2.qiniup.com)</option>
              <option value="z1">华北 - 河北 (z1 · up-z1.qiniup.com)</option>
              <option value="z2">华南 - 广东 (z2 · up-z2.qiniup.com)</option>
              <option value="na0">北美 - 洛杉矶 (na0 · up-na0.qiniup.com)</option>
              <option value="as0">亚太 - 新加坡 (as0 · up-as0.qiniup.com)</option>
              <option value="custom">自定义上传域名</option>
            </select>
          </div>
        </div>

        <div v-if="form.qiniu_region === 'custom'">
          <label class="mb-1 block text-xs text-ink-600">自定义上传入口地址（HTTPS）</label>
          <input
            v-model="form.qiniu_upload_host"
            type="url"
            placeholder="例如：https://up-z0.qiniup.com"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <label class="mb-1 block text-xs text-ink-600">外链 CDN 加速域名（含协议，末尾无需斜杠）</label>
          <input
            v-model="form.qiniu_domain"
            type="url"
            placeholder="例如：https://img.example.com"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">云端目录前缀（选填）</label>
            <input
              v-model="form.qiniu_key_prefix"
              type="text"
              placeholder="例如：sujian（留空则直接存 covers/）"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">图片瘦身 / 样式后缀（选填，一般留空）</label>
            <input
              v-model="form.qiniu_style_suffix"
              type="text"
              placeholder="如七牛样式 -watermark 或 ?imageslim"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <p class="mt-1 text-[11px] text-ink-400">
              拼在七牛云外链末尾的云端样式/水印参数；本站上传时已自动压缩为 WebP，无额外样式需求留空即可。
            </p>
          </div>
        </div>

        <!-- Live URL Preview -->
        <div class="rounded-xl border border-paper-200 bg-paper-50/70 px-3.5 py-2.5 text-[11px] text-ink-500 space-y-1">
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="font-medium text-ink-700">前台优先加载：</span>
            <code class="break-all rounded bg-white px-1.5 py-0.5 text-ink-800">{{ previewCdnUrl }}</code>
          </div>
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="font-medium text-ink-700">异常兜底本地：</span>
            <code class="rounded bg-white px-1.5 py-0.5 text-ink-600">/uploads/covers/2026/12/21/20261221asdfgh.webp</code>
          </div>
        </div>

        <!-- Test Result Banner -->
        <div
          v-if="testResult"
          class="rounded-xl border px-4 py-3 text-xs"
          :class="
            testResult.ok
              ? 'border-emerald-200 bg-emerald-50/80 text-emerald-900'
              : 'border-rose-200 bg-rose-50/80 text-rose-800'
          "
        >
          <div class="font-semibold">{{ testResult.ok ? '✓ 七牛云上传与外链读取均正常' : '✗ 七牛云连接检测未通过' }}</div>
          <p class="mt-1 leading-relaxed">{{ testResult.message }}</p>
        </div>

        <!-- Sync Result Banner -->
        <div
          v-if="syncResult"
          class="rounded-xl border px-4 py-3 text-xs"
          :class="
            syncResult.failed === 0
              ? 'border-emerald-200 bg-emerald-50/80 text-emerald-900'
              : 'border-amber-200 bg-amber-50/80 text-amber-900'
          "
        >
          <div class="font-semibold">
            历史图片同步完成：共扫描 {{ syncResult.total }} 张，成功 {{ syncResult.synced }} 张，失败 {{ syncResult.failed }} 张
          </div>
          <ul v-if="syncResult.errors?.length" class="mt-1.5 list-disc space-y-0.5 pl-4 text-[11px]">
            <li v-for="(err, i) in syncResult.errors" :key="i">{{ err }}</li>
          </ul>
        </div>
      </section>

      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            :disabled="testing"
            class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900 disabled:opacity-50"
            @click="runTest"
          >
            {{ testing ? '测试上传与读取中...' : '测试七牛云连接' }}
          </button>
          <button
            type="button"
            :disabled="syncing"
            class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900 disabled:opacity-50"
            @click="runSync"
          >
            {{ syncing ? '同步历史图片中...' : '一键同步本地历史图片' }}
          </button>
        </div>

        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ saving ? '保存中...' : '保存存储设置' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { request, extractErrorMessage } = useApi()
const { fetchSiteConfig } = useSiteConfig()
const { resetMediaFallback } = useMediaUrl()
const toast = useToast()

const loaded = ref(false)
const saving = ref(false)
const testing = ref(false)
const syncing = ref(false)
const secretKeySet = ref(false)

const form = reactive({
  qiniu_enabled: false,
  qiniu_access_key: '',
  qiniu_secret_key: '',
  qiniu_bucket: '',
  qiniu_domain: '',
  qiniu_region: 'z0',
  qiniu_upload_host: '',
  qiniu_key_prefix: '',
  qiniu_style_suffix: '',
})

const testResult = ref<{
  ok: boolean
  upload_ok: boolean
  cdn_ok: boolean
  upload_latency_ms: number
  cdn_latency_ms: number
  message: string
} | null>(null)

const syncResult = ref<{
  total: number
  synced: number
  failed: number
  errors: string[]
} | null>(null)

const previewCdnUrl = computed(() => {
  const sampleRel = 'covers/2026/12/21/20261221asdfgh.webp'
  const domain = form.qiniu_domain.trim().replace(/\/+$/, '')
  if (!form.qiniu_enabled || !domain) return `/uploads/${sampleRel}（当前走本地）`
  const prefix = form.qiniu_key_prefix.trim().replace(/^\/+|\/+$/g, '')
  const key = prefix ? `${prefix}/${sampleRel}` : sampleRel
  const suffix = form.qiniu_style_suffix.trim()
  return `${domain}/${key}${suffix}`
})

onMounted(async () => {
  try {
    const cfg = await request<Record<string, any>>('/admin/settings')
    const st = cfg.storage || {}
    form.qiniu_enabled = Boolean(st.qiniu_enabled ?? false)
    form.qiniu_access_key = st.qiniu_access_key || ''
    form.qiniu_secret_key = ''
    secretKeySet.value = Boolean(st.qiniu_secret_key_set)
    form.qiniu_bucket = st.qiniu_bucket || ''
    form.qiniu_domain = st.qiniu_domain || ''
    form.qiniu_region = st.qiniu_region || 'z0'
    form.qiniu_upload_host = st.qiniu_upload_host || ''
    form.qiniu_key_prefix = (st.qiniu_key_prefix || '').replace(/\/+$/, '')
    form.qiniu_style_suffix = st.qiniu_style_suffix || ''
    loaded.value = true
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
})

async function save(silent = false): Promise<boolean> {
  if (form.qiniu_enabled && !form.qiniu_domain.trim()) {
    toast.error('开启七牛云加速前，请先填写外链 CDN 加速域名')
    return false
  }
  saving.value = true
  try {
    await request('/admin/settings', {
      method: 'PUT',
      body: { storage: { ...form } },
    })
    if (form.qiniu_secret_key.trim()) {
      secretKeySet.value = true
      form.qiniu_secret_key = ''
    }
    await fetchSiteConfig(true)
    resetMediaFallback()
    if (!silent) toast.success('存储与图床设置已保存')
    return true
  } catch (err) {
    toast.error(extractErrorMessage(err))
    return false
  } finally {
    saving.value = false
  }
}

async function runTest() {
  testing.value = true
  testResult.value = null
  try {
    const res = await request<any>('/admin/storage/test-qiniu', {
      method: 'POST',
      body: { ...form },
    })
    testResult.value = res
    if (res.ok) toast.success('七牛云上传与 CDN 读取均正常')
    else toast.error(res.message || '七牛云连接测试失败')
  } catch (err) {
    toast.error(extractErrorMessage(err, '测试请求失败'))
  } finally {
    testing.value = false
  }
}

async function runSync() {
  const saved = await save(true)
  if (!saved) return
  syncing.value = true
  syncResult.value = null
  try {
    const res = await request<{ total: number; synced: number; failed: number; errors: string[] }>(
      '/admin/storage/sync-qiniu',
      { method: 'POST' },
    )
    syncResult.value = res
    resetMediaFallback()
    if (res.failed === 0 && res.total > 0) {
      toast.success(`已将全部 ${res.synced} 张本地图片同步到七牛云`)
    } else if (res.total === 0) {
      toast.info(res.errors?.[0] || '本地暂无待同步的图片')
    } else {
      toast.error(`同步完成：成功 ${res.synced}，失败 ${res.failed}`)
    }
  } catch (err) {
    toast.error(extractErrorMessage(err, '同步失败'))
  } finally {
    syncing.value = false
  }
}
</script>
