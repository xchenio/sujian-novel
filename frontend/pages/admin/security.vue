<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">安全与防刷</h1>
      <p class="mt-1 text-xs text-ink-500">
        统一管理人机安全验证、防恶意注册策略、评论违禁词与外链拦截、IP 黑名单及应急评论审核
      </p>
    </div>

    <!-- Pending Comments Moderation Panel (Shown whenever pending comments exist or moderation switch is on) -->
    <section
      v-if="pendingComments.length > 0 || form.comment_require_moderation"
      class="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/50 p-5"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">
            待审评论队列
            <span class="ml-1.5 inline-flex rounded-full bg-amber-600 px-2 py-0.5 text-[11px] font-medium text-white">
              {{ pendingComments.length }}
            </span>
          </h2>
          <p class="mt-0.5 text-xs text-ink-500">开启「评论先审后发」应急模式后，普通作者的新评论会在此等待放行</p>
        </div>
        <button
          type="button"
          class="rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs text-ink-700 hover:border-ink-900"
          @click="loadPendingComments"
        >
          刷新队列
        </button>
      </div>

      <div v-if="pendingComments.length === 0" class="rounded-xl border border-paper-200 bg-white/80 py-6 text-center text-xs text-ink-400">
        当前没有待审核的评论
      </div>

      <div v-else class="space-y-2.5">
        <div
          v-for="item in pendingComments"
          :key="item.id"
          class="rounded-xl border border-paper-200 bg-white p-3.5 text-xs"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex flex-wrap items-center gap-2 text-ink-500">
              <span class="font-medium text-ink-900">{{ item.user.nickname }}</span>
              <span>评论于</span>
              <NuxtLink
                :to="item.work_type === 'collection' ? `/collections/${item.work_id}` : `/singles/${item.work_id}`"
                class="font-medium text-ink-800 underline underline-offset-2"
              >
                《{{ item.work_title }}》
              </NuxtLink>
              <span>· {{ formatDate(item.created_at) }}</span>
            </div>
            <div class="flex items-center gap-2">
              <button
                type="button"
                :disabled="moderatingId === item.id"
                class="rounded-lg bg-emerald-700 px-3 py-1 text-[11px] font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
                @click="moderateComment(item.id, 'approve')"
              >
                通过展示
              </button>
              <button
                type="button"
                :disabled="moderatingId === item.id"
                class="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                @click="moderateComment(item.id, 'reject')"
              >
                拦截删除
              </button>
            </div>
          </div>
          <p class="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-ink-800">{{ item.content }}</p>
        </div>
      </div>
    </section>

    <form v-if="loaded" class="space-y-5" @submit.prevent="save">
      <!-- Card 1: Human Verification (SVG Math / Cloudflare Turnstile) -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">1. 人机安全验证（防脚本刷发邮件与机刷）</h2>
          <p class="mt-0.5 text-xs text-ink-400">
            推荐默认使用「内置算术图形验证码」，100% 本地自托管且国内零延迟；也可随时填入密钥切换为 Cloudflare Turnstile 无感验证
          </p>
        </div>

        <div class="grid gap-3 sm:grid-cols-3">
          <button
            v-for="opt in providerOptions"
            :key="opt.value"
            type="button"
            class="rounded-xl border p-3.5 text-left transition"
            :class="
              form.captcha_provider === opt.value
                ? 'border-ink-900 bg-paper-50 ring-1 ring-ink-900'
                : 'border-paper-200 bg-white hover:border-paper-300'
            "
            @click="form.captcha_provider = opt.value"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-semibold text-ink-900">{{ opt.label }}</span>
              <span
                v-if="opt.badge"
                class="rounded-full bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700"
              >
                {{ opt.badge }}
              </span>
            </div>
            <p class="mt-1 text-[11px] leading-relaxed text-ink-500">{{ opt.desc }}</p>
          </button>
        </div>

        <div v-if="form.captcha_provider !== 'none'" class="flex flex-wrap gap-4 border-t border-paper-200 pt-3.5 text-xs">
          <label class="inline-flex cursor-pointer items-center gap-2 text-ink-700">
            <input v-model="form.captcha_on_register" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>获取注册 / 找回密码邮箱验证码时校验（强烈建议开启）</span>
          </label>
          <label class="inline-flex cursor-pointer items-center gap-2 text-ink-700">
            <input v-model="form.captcha_on_comment" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>普通作者发表评论与回复时校验（平时可关，遇刷屏可开）</span>
          </label>
        </div>

        <!-- Cloudflare Turnstile Keys -->
        <div
          v-if="form.captcha_provider === 'turnstile'"
          class="space-y-3 rounded-xl border border-paper-200 bg-paper-50/70 p-4"
        >
          <div class="text-xs text-ink-600">
            前往 Cloudflare 控制台 → <strong>Turnstile</strong> 免费创建站点并绑定你的正式域名，即可获取下方两个密钥：
          </div>
          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="mb-1 block text-xs text-ink-600">Site Key（站点公钥）</label>
              <input
                v-model="form.turnstile_site_key"
                type="text"
                autocomplete="off"
                placeholder="例如：0x4AAAAAAA..."
                class="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 font-mono text-xs focus:border-ink-900 focus:outline-none"
              />
            </div>
            <div>
              <label class="mb-1 flex items-center justify-between text-xs text-ink-600">
                <span>Secret Key（服务端密钥）</span>
                <span v-if="turnstileSecretSet" class="text-[11px] text-emerald-700">已安全保存，留空不修改</span>
              </label>
              <input
                v-model="form.turnstile_secret_key"
                type="password"
                autocomplete="new-password"
                :placeholder="turnstileSecretSet ? '已保存，如需更换请输入新密钥' : '请输入 Turnstile Secret Key'"
                class="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 font-mono text-xs focus:border-ink-900 focus:outline-none"
              />
            </div>
          </div>
        </div>
      </section>

      <!-- Card 2: Anti-Malicious Registration -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">2. 防恶意注册策略</h2>
          <p class="mt-0.5 text-xs text-ink-400">拦截一次性临时邮箱与同 IP 批量小号注册（前台注册表单已默认内置隐藏蜜罐防纯脚本）</p>
        </div>

        <label class="flex cursor-pointer items-start gap-2.5 rounded-xl border border-paper-200 bg-paper-50/60 p-3.5 text-xs">
          <input v-model="form.block_disposable_email" type="checkbox" class="mt-0.5 h-4 w-4 accent-ink-900" />
          <div>
            <div class="font-medium text-ink-900">
              自动拦截常见一次性临时邮箱（内置 {{ builtinDisposableCount }} 个常见临时邮箱域名）
            </div>
            <div class="mt-0.5 text-ink-500">如 10minutemail、guerrillamail、yopmail、mailinator、tempmail 等及其子域名</div>
          </div>
        </label>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">邮箱域名规则模式</label>
            <select
              v-model="form.email_domain_mode"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            >
              <option value="blacklist">黑名单模式（禁止下方列出的域名）</option>
              <option value="whitelist">白名单模式（仅允许下方列出的常用邮箱）</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">同 IP 每日最多注册账号数（0 表示不限）</label>
            <input
              v-model.number="form.max_registrations_per_ip_day"
              type="number"
              min="0"
              max="100"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div>
          <div class="mb-1 flex flex-wrap items-center justify-between gap-2 text-xs">
            <label class="text-ink-600">
              {{ form.email_domain_mode === 'whitelist' ? '允许注册的邮箱域名白名单' : '自定义禁止注册的邮箱域名黑名单' }}
              <span class="text-ink-400">（每行一个或用逗号隔开，如 example.com）</span>
            </label>
            <button
              v-if="form.email_domain_mode === 'whitelist'"
              type="button"
              class="text-[11px] font-medium text-accent-700 underline underline-offset-2 hover:text-accent-900"
              @click="fillCommonWhitelist"
            >
              一键填入常见主流邮箱
            </button>
          </div>
          <textarea
            v-model="emailDomainText"
            rows="3"
            :placeholder="form.email_domain_mode === 'whitelist' ? 'qq.com\n163.com\n126.com\ngmail.com\noutlook.com' : 'spam-domain.xyz\nbadmail.top'"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs leading-relaxed focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
      </section>

      <!-- Card 3: Anti-Malicious Comments & IP Blacklist -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">3. 防恶意评论与 IP 黑名单</h2>
          <p class="mt-0.5 text-xs text-ink-400">过滤广告引流网址、敏感违禁词、短时间重复刷屏，并支持新号冷却与异常 IP 封禁</p>
        </div>

        <div class="grid gap-2.5 sm:grid-cols-2 text-xs">
          <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-paper-200 bg-paper-50/50 px-3.5 py-2.5 text-ink-800">
            <input v-model="form.comment_block_links" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>禁止评论包含外部网址链接（防广告引流）</span>
          </label>
          <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-paper-200 bg-paper-50/50 px-3.5 py-2.5 text-ink-800">
            <input v-model="form.comment_block_duplicates" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>禁止 10 分钟内重复发送相同评论（防复读刷屏）</span>
          </label>
          <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-paper-200 bg-paper-50/50 px-3.5 py-2.5 text-ink-800">
            <input v-model="form.exempt_editors_from_filters" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>特约作者 / 编辑 / 超管豁免词库、外链与冷却限制</span>
          </label>
          <label
            class="flex cursor-pointer items-center gap-2 rounded-xl border px-3.5 py-2.5 transition"
            :class="
              form.comment_require_moderation
                ? 'border-amber-300 bg-amber-50 text-amber-900 font-medium'
                : 'border-paper-200 bg-paper-50/50 text-ink-800'
            "
          >
            <input v-model="form.comment_require_moderation" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>应急：普通作者评论先审后发（需在上方放行）</span>
          </label>
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">新注册账号评论冷却期（分钟，0 表示注册后立即能评论）</label>
            <input
              v-model.number="form.comment_new_user_cooldown_minutes"
              type="number"
              min="0"
              max="10080"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">单用户每分钟最多发表评论数（1–60）</label>
            <input
              v-model.number="form.comment_rate_limit_per_min"
              type="number"
              min="1"
              max="60"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div>
          <div class="mb-1 flex items-center justify-between text-xs">
            <label class="text-ink-600">自定义敏感词 / 广告违禁词库（每行一个或用逗号隔开，忽略大小写）</label>
            <span class="text-[11px] text-ink-400">当前 {{ keywordCount }} 条</span>
          </div>
          <textarea
            v-model="blockedKeywordsText"
            rows="4"
            placeholder="加微信&#10;代发论文&#10;博彩&#10;刷单兼职"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-xs leading-relaxed focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <div class="mb-1 flex items-center justify-between text-xs">
            <label class="text-ink-600">IP 封禁黑名单（拦截注册、发验证码与评论，支持单个 IP 或 CIDR 网段）</label>
            <span class="text-[11px] text-ink-400">当前 {{ ipCount }} 条</span>
          </div>
          <textarea
            v-model="blockedIpsText"
            rows="3"
            placeholder="192.0.2.15&#10;198.51.100.0/24"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-mono text-xs leading-relaxed focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
      </section>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ saving ? '保存中...' : '保存安全与防刷设置' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
import type { UserBrief } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

interface PendingCommentItem {
  id: number
  work_id: number
  work_title: string
  work_type: string
  chapter_id: number | null
  parent_id: number | null
  content: string
  created_at: string
  user: UserBrief
}

const { request, extractErrorMessage } = useApi()
const { fetchSiteConfig } = useSiteConfig()
const toast = useToast()

const loaded = ref(false)
const saving = ref(false)
const moderatingId = ref<number | null>(null)
const turnstileSecretSet = ref(false)
const builtinDisposableCount = ref(90)
const commonEmailWhitelist = ref<string[]>([
  'qq.com',
  'foxmail.com',
  '163.com',
  '126.com',
  'yeah.net',
  'sina.com',
  'sohu.com',
  'aliyun.com',
  'gmail.com',
  'outlook.com',
  'hotmail.com',
  'icloud.com',
])
const pendingComments = ref<PendingCommentItem[]>([])

const providerOptions: Array<{
  value: 'none' | 'math' | 'turnstile'
  label: string
  badge?: string
  desc: string
}> = [
  {
    value: 'math',
    label: '内置算术图形验证码',
    badge: '推荐',
    desc: '后端实时生成 SVG 算术题，100% 自托管零外部依赖，国内打开极快。',
  },
  {
    value: 'turnstile',
    label: 'Cloudflare Turnstile',
    desc: '免费无感人机验证，对抗高阶代理池更强；需在下方填写 Site Key 与 Secret Key。',
  },
  {
    value: 'none',
    label: '关闭人机验证',
    desc: '仅保留邮箱 OTP 与频率限流；适合内网测试，公网运行不建议关闭。',
  },
]

const form = reactive({
  captcha_provider: 'math' as 'none' | 'math' | 'turnstile',
  captcha_on_register: true,
  captcha_on_comment: false,
  turnstile_site_key: '',
  turnstile_secret_key: '',
  block_disposable_email: true,
  email_domain_mode: 'blacklist' as 'blacklist' | 'whitelist',
  max_registrations_per_ip_day: 3,
  comment_block_links: true,
  comment_block_duplicates: true,
  comment_new_user_cooldown_minutes: 0,
  comment_rate_limit_per_min: 6,
  comment_require_moderation: false,
  exempt_editors_from_filters: true,
})

const emailDomainText = ref('')
const blockedKeywordsText = ref('')
const blockedIpsText = ref('')

function splitTokens(raw: string): string[] {
  return raw
    .split(/[\r\n,，;；]+/)
    .map((s) => s.trim())
    .filter(Boolean)
}

const keywordCount = computed(() => splitTokens(blockedKeywordsText.value).length)
const ipCount = computed(() => splitTokens(blockedIpsText.value).length)

function fillCommonWhitelist() {
  emailDomainText.value = commonEmailWhitelist.value.join('\n')
}

async function loadPendingComments() {
  try {
    pendingComments.value = await request<PendingCommentItem[]>('/admin/comments/pending')
  } catch {
    pendingComments.value = []
  }
}

async function moderateComment(id: number, action: 'approve' | 'reject') {
  moderatingId.value = id
  try {
    const res = await request<{ message: string }>(`/admin/comments/${id}/moderate`, {
      method: 'POST',
      body: { action },
    })
    toast.success(res.message)
    await loadPendingComments()
  } catch (err) {
    toast.error(extractErrorMessage(err, '操作失败'))
  } finally {
    moderatingId.value = null
  }
}

onMounted(async () => {
  try {
    const [cfg] = await Promise.all([request<Record<string, any>>('/admin/settings'), loadPendingComments()])
    const sec = cfg.security || {}
    form.captcha_provider = sec.captcha_provider || 'math'
    form.captcha_on_register = Boolean(sec.captcha_on_register ?? true)
    form.captcha_on_comment = Boolean(sec.captcha_on_comment ?? false)
    form.turnstile_site_key = sec.turnstile_site_key || ''
    form.turnstile_secret_key = ''
    turnstileSecretSet.value = Boolean(sec.turnstile_secret_key_set)
    builtinDisposableCount.value = Number(sec.builtin_disposable_count || 90)
    if (Array.isArray(sec.common_email_whitelist) && sec.common_email_whitelist.length) {
      commonEmailWhitelist.value = sec.common_email_whitelist
    }

    form.block_disposable_email = Boolean(sec.block_disposable_email ?? true)
    form.email_domain_mode = sec.email_domain_mode === 'whitelist' ? 'whitelist' : 'blacklist'
    emailDomainText.value = Array.isArray(sec.email_domain_list) ? sec.email_domain_list.join('\n') : ''
    form.max_registrations_per_ip_day = Number(sec.max_registrations_per_ip_day ?? 3)

    form.comment_block_links = Boolean(sec.comment_block_links ?? true)
    form.comment_block_duplicates = Boolean(sec.comment_block_duplicates ?? true)
    form.comment_new_user_cooldown_minutes = Number(sec.comment_new_user_cooldown_minutes ?? 0)
    form.comment_rate_limit_per_min = Number(sec.comment_rate_limit_per_min ?? 6)
    form.comment_require_moderation = Boolean(sec.comment_require_moderation ?? false)
    form.exempt_editors_from_filters = Boolean(sec.exempt_editors_from_filters ?? true)
    blockedKeywordsText.value = Array.isArray(sec.blocked_keywords) ? sec.blocked_keywords.join('\n') : ''
    blockedIpsText.value = Array.isArray(sec.blocked_ips) ? sec.blocked_ips.join('\n') : ''

    loaded.value = true
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
})

async function save() {
  if (form.captcha_provider === 'turnstile') {
    if (!form.turnstile_site_key.trim() || (!form.turnstile_secret_key.trim() && !turnstileSecretSet.value)) {
      toast.error('启用 Cloudflare Turnstile 前，请先填写 Site Key 与 Secret Key')
      return
    }
  }
  saving.value = true
  try {
    await request('/admin/settings', {
      method: 'PUT',
      body: {
        security: {
          ...form,
          email_domain_list: splitTokens(emailDomainText.value),
          blocked_keywords: splitTokens(blockedKeywordsText.value),
          blocked_ips: splitTokens(blockedIpsText.value),
        },
      },
    })
    if (form.turnstile_secret_key.trim()) {
      turnstileSecretSet.value = true
      form.turnstile_secret_key = ''
    }
    await fetchSiteConfig(true)
    toast.success('安全与防刷设置已保存并全站生效')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    saving.value = false
  }
}
</script>
