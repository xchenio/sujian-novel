<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">展示与功能</h1>
      <p class="mt-1 text-xs text-ink-500">自定义内容形态称呼、分页条数、首页站点纪事面板以及全站互动功能开关</p>
    </div>

    <form v-if="loaded" class="space-y-5" @submit.prevent="save">
      <!-- Content Type Naming & Pagination -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">内容称呼与分页</h2>
          <p class="mt-0.5 text-xs text-ink-400">修改后全站导航、卡片徽章、写作入口与翻页数量将即时同步</p>
        </div>

        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label class="mb-1 block text-xs text-ink-600">单篇文章称呼</label>
            <input
              v-model="siteInfo.single_label"
              type="text"
              maxlength="12"
              placeholder="如：单篇 / 短篇"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">多篇聚合称呼</label>
            <input
              v-model="siteInfo.collection_label"
              type="text"
              maxlength="12"
              placeholder="如：文集 / 专栏 / 书卷"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">每页显示篇数（1～50）</label>
            <input
              v-model.number="siteInfo.home_page_size"
              type="number"
              min="1"
              max="50"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">简介字数上限（20～2000）</label>
            <input
              v-model.number="siteInfo.summary_max_length"
              type="number"
              min="20"
              max="2000"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">{{ siteInfo.single_label || '单篇' }}频道页描述（留空则隐藏）</label>
            <input
              v-model="siteInfo.single_description"
              type="text"
              maxlength="120"
              placeholder="例如：独立成篇的短篇小说、散文与随笔，片刻即可读完。"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">{{ siteInfo.collection_label || '文集' }}频道页描述（留空则隐藏）</label>
            <input
              v-model="siteInfo.collection_description"
              type="text"
              maxlength="120"
              placeholder="例如：长篇连载、散文集与系列故事合集，适合慢慢翻阅。"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2 text-xs">
          <span class="text-ink-400">一键套用推荐组合：</span>
          <button
            v-for="pair in labelPresets"
            :key="pair.label"
            type="button"
            class="rounded-full border border-paper-300 bg-paper-50 px-3 py-1 text-ink-700 transition hover:border-ink-900 hover:bg-white"
            @click="applyLabelPreset(pair.single, pair.collection)"
          >
            {{ pair.label }}
          </button>
        </div>
      </section>

      <!-- Site Chronicle Widget -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-sm font-semibold text-ink-900">首页「站点纪事」面板</h2>
            <p class="mt-0.5 text-xs text-ink-400">展示纸间日签、实时文库统计与三环时光盘</p>
          </div>
          <label class="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs font-medium text-ink-800">
            <input v-model="features.show_home_chronicle" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>{{ features.show_home_chronicle ? '首页已展示' : '首页已隐藏' }}</span>
          </label>
        </div>

        <div class="space-y-5 border-t border-paper-200 pt-4">
          <div class="grid gap-4 sm:grid-cols-3">
            <div>
              <label class="mb-1 block text-xs text-ink-600">网站发布日期（计算运行天数）</label>
              <input
                v-model="siteInfo.launch_date"
                type="date"
                class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label class="mb-1 block text-xs text-ink-600">日签自动更新周期（小时）</label>
              <div class="flex items-center gap-2">
                <input
                  v-model.number="siteInfo.quote_refresh_hours"
                  type="number"
                  min="1"
                  max="168"
                  class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
                />
                <span class="shrink-0 text-xs text-ink-500">小时</span>
              </div>
            </div>
            <div>
              <label class="mb-1 block text-xs text-ink-600">多接口调度策略</label>
              <select
                v-model="siteInfo.hitokoto_mode"
                class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
              >
                <option value="priority">按顺序容灾（超时自动切下一个）</option>
                <option value="random">随机轮询（失败自动换下一个）</option>
              </select>
            </div>
          </div>

          <!-- Multi-Source External Quote APIs Manager & Latency Tester -->
          <div class="space-y-3 rounded-xl border border-paper-200 bg-paper-50/60 p-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <label class="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-ink-900">
                <input v-model="siteInfo.enable_hitokoto" type="checkbox" class="h-4 w-4 accent-ink-900" />
                <span>优先使用外部一言 / 诗词接口池（可配置多个并测速）</span>
              </label>

              <div class="flex items-center gap-2 text-xs">
                <button
                  type="button"
                  :disabled="testingAll || hitokotoSources.length === 0"
                  class="rounded-lg border border-paper-300 bg-white px-3 py-1 font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900 disabled:opacity-40"
                  @click="testAllSources"
                >
                  {{ testingAll ? '测速中...' : '一键测试全部接口' }}
                </button>
                <button
                  type="button"
                  class="rounded-lg bg-ink-900 px-3 py-1 font-medium text-paper-50 hover:bg-ink-700"
                  @click="addSource"
                >
                  + 添加接口
                </button>
              </div>
            </div>

            <div class="space-y-2.5">
              <div
                v-for="(src, idx) in hitokotoSources"
                :key="src.id"
                class="space-y-2 rounded-xl border border-paper-200 bg-white p-3.5"
              >
                <!-- Row 1: Priority, Enable, Name, Order Controls, Timeout, Test & Delete -->
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="flex min-w-[200px] flex-1 items-center gap-2">
                    <span class="inline-flex h-5 min-w-[22px] shrink-0 items-center justify-center rounded-md bg-paper-200 px-1 font-mono text-[10px] font-semibold text-ink-600">
                      #{{ idx + 1 }}
                    </span>
                    <input
                      v-model="src.enabled"
                      type="checkbox"
                      class="h-4 w-4 shrink-0 accent-ink-900"
                      title="启用此接口"
                    />
                    <input
                      v-model="src.name"
                      type="text"
                      placeholder="接口名称"
                      class="min-w-0 flex-1 rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1.5 text-xs font-medium text-ink-900 focus:border-ink-900 focus:bg-white focus:outline-none"
                    />
                  </div>

                  <div class="flex shrink-0 items-center gap-1.5 whitespace-nowrap">
                    <div class="inline-flex items-center overflow-hidden rounded-lg border border-paper-300 bg-paper-50">
                      <button
                        type="button"
                        :disabled="idx === 0"
                        title="上移（提高优先级）"
                        class="px-2 py-1 text-xs text-ink-600 transition hover:bg-white hover:text-ink-900 disabled:opacity-30"
                        @click="moveSource(idx, -1)"
                      >
                        ↑
                      </button>
                      <span class="h-3.5 w-px bg-paper-300" />
                      <button
                        type="button"
                        :disabled="idx === hitokotoSources.length - 1"
                        title="下移（降低优先级）"
                        class="px-2 py-1 text-xs text-ink-600 transition hover:bg-white hover:text-ink-900 disabled:opacity-30"
                        @click="moveSource(idx, 1)"
                      >
                        ↓
                      </button>
                    </div>

                    <div class="inline-flex items-center gap-1 text-[11px] text-ink-500">
                      <input
                        v-model.number="src.timeout_ms"
                        type="number"
                        min="500"
                        max="8000"
                        step="100"
                        title="超时毫秒"
                        class="w-16 rounded-lg border border-paper-300 bg-paper-50 px-2 py-1 text-center text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
                      />
                      <span>ms</span>
                    </div>

                    <button
                      type="button"
                      :disabled="testingId === src.id"
                      class="whitespace-nowrap rounded-lg border border-paper-300 bg-paper-50 px-3 py-1 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:bg-white disabled:opacity-40"
                      @click="testSingleSource(src)"
                    >
                      {{ testingId === src.id ? '测速中' : '测速' }}
                    </button>
                    <button
                      type="button"
                      class="whitespace-nowrap rounded-lg px-2 py-1 text-xs text-ink-400 transition hover:bg-rose-50 hover:text-rose-600"
                      @click="removeSource(idx)"
                    >
                      删除
                    </button>
                  </div>
                </div>

                <!-- Row 2: Full-width URL -->
                <div>
                  <input
                    v-model="src.url"
                    type="url"
                    placeholder="https://v1.hitokoto.cn/?c=d&c=i&encode=json"
                    class="w-full rounded-lg border border-paper-300 bg-paper-50 px-3 py-1.5 font-mono text-[11px] text-ink-700 focus:border-ink-900 focus:bg-white focus:outline-none"
                  />
                </div>

                <!-- Live Latency & Sample Output Row -->
                <div
                  v-if="probeMap[src.id]"
                  class="flex flex-wrap items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-[11px]"
                  :class="probeMap[src.id].ok ? 'bg-emerald-50/70 text-emerald-900' : 'bg-rose-50/80 text-rose-800'"
                >
                  <div class="min-w-0 flex-1 truncate">
                    <span class="font-semibold">{{ probeMap[src.id].ok ? '✓ 可用' : '✗ 不可用' }}</span>
                    <span class="mx-1.5 opacity-40">|</span>
                    <span v-if="probeMap[src.id].ok">
                      {{ probeMap[src.id].text }}
                      <span v-if="probeMap[src.id].source" class="opacity-70">—— {{ probeMap[src.id].source }}</span>
                    </span>
                    <span v-else>{{ probeMap[src.id].error }}</span>
                  </div>
                  <span
                    class="shrink-0 rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold tabular-nums"
                    :class="latencyBadgeClass(probeMap[src.id])"
                  >
                    {{ probeMap[src.id].latency_ms }} ms
                  </span>
                </div>
              </div>
            </div>
            <p class="text-[11px] text-ink-400">
              自动兼容常见一言 / 今日诗词 JSON 格式与纯文本接口；当所有启用接口均超时或不可用时，将无缝切换为下方预设语录。
            </p>
          </div>

          <div>
            <div class="mb-1 flex items-center justify-between text-xs text-ink-600">
              <span>预设日签语录库（兜底，每行一条；外部接口关闭或全部超时时自动从中随机展示）</span>
              <span class="text-ink-400">当前 {{ parsedPresets.length }} 条</span>
            </div>
            <textarea
              v-model="presetsText"
              rows="5"
              placeholder="每行输入一条预设语录..."
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm leading-relaxed focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>
      </section>

      <!-- Published Work Revision Review Policy -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">已发布作品修改审稿策略</h2>
          <p class="mt-0.5 text-xs text-ink-400">控制普通作者修改已上线作品时，哪些改动需要重新进入编辑审核队列</p>
        </div>

        <div class="rounded-xl border border-paper-200 bg-paper-50/80 px-3.5 py-2.5 text-xs leading-relaxed text-ink-600">
          <span class="font-medium text-ink-800">固定免审规则：</span>
          单篇调整「分类」、文集调整「分类」与「连载状态」始终免审即时生效；特约作者、编辑与超级管理员的全部发布与修改均免审。
        </div>

        <div class="divide-y divide-paper-200/80">
          <label class="flex cursor-pointer items-start justify-between gap-4 py-3 text-sm">
            <div>
              <div class="font-medium text-ink-900">修改已发布单篇 / 章节的「标题与正文」需重新审核</div>
              <p class="mt-0.5 text-xs text-ink-400">
                开启后，普通作者修正已上线正文会暂存在修订草稿中，编辑通过后再替换线上内容；关闭后点击提交即刻更新上线
              </p>
            </div>
            <input v-model="features.review_published_body_edit" type="checkbox" class="mt-1 h-4 w-4 shrink-0 accent-ink-900" />
          </label>

          <label class="flex cursor-pointer items-start justify-between gap-4 py-3 text-sm">
            <div>
              <div class="font-medium text-ink-900">修改已发布作品的「封面、简介、标签与文集名称」需重新审核</div>
              <p class="mt-0.5 text-xs text-ink-400">
                开启后，相关基础信息改动将进入编辑审稿队列，审核期间前台保留原版；关闭后保存即刻生效
              </p>
            </div>
            <input v-model="features.review_published_meta_edit" type="checkbox" class="mt-1 h-4 w-4 shrink-0 accent-ink-900" />
          </label>
        </div>
      </section>

      <!-- Community Feature Switches -->
      <section class="space-y-3 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <h2 class="text-sm font-semibold text-ink-900">全站社区开关</h2>
        <label class="flex cursor-pointer items-center justify-between py-1 text-sm">
          <span>开放新用户通过邮箱注册</span>
          <input v-model="features.allow_registration" type="checkbox" class="h-4 w-4 accent-ink-900" />
        </label>
        <label class="flex cursor-pointer items-center justify-between py-1 text-sm">
          <span>开放作品与章节评论功能</span>
          <input v-model="features.allow_comments" type="checkbox" class="h-4 w-4 accent-ink-900" />
        </label>
        <label class="flex cursor-pointer items-center justify-between py-1 text-sm">
          <span>允许作者投稿时自定义创建新标签</span>
          <input v-model="features.allow_custom_tags" type="checkbox" class="h-4 w-4 accent-ink-900" />
        </label>
      </section>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
        >
          {{ saving ? '保存中...' : '保存展示与功能设置' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { request, extractErrorMessage } = useApi()
const { fetchSiteConfig } = useSiteConfig()
const toast = useToast()

const loaded = ref(false)
const saving = ref(false)

interface QuoteSourceItem {
  id: string
  name: string
  url: string
  enabled: boolean
  timeout_ms: number
}

interface QuoteProbeResult {
  id: string
  ok: boolean
  status_code?: number | null
  latency_ms: number
  text: string
  source: string
  error?: string | null
}

const siteInfo = reactive({
  single_label: '单篇',
  collection_label: '集',
  single_description: '独立成篇的短篇小说、散文与随笔，片刻即可读完。',
  collection_description: '长篇连载、散文集与系列故事合集，适合慢慢翻阅。',
  home_page_size: 10,
  summary_max_length: 200,
  launch_date: '2026-12-20',
  enable_hitokoto: true,
  hitokoto_mode: 'priority',
  quote_refresh_hours: 1,
})

const hitokotoSources = ref<QuoteSourceItem[]>([])
const probeMap = reactive<Record<string, QuoteProbeResult>>({})
const testingAll = ref(false)
const testingId = ref('')

const presetsText = ref('')
const parsedPresets = computed(() =>
  presetsText.value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean),
)

function addSource() {
  hitokotoSources.value.push({
    id: `custom-${Date.now().toString(36)}`,
    name: `自定义接口 ${hitokotoSources.value.length + 1}`,
    url: '',
    enabled: true,
    timeout_ms: 2200,
  })
}

function removeSource(idx: number) {
  const item = hitokotoSources.value[idx]
  if (item) delete probeMap[item.id]
  hitokotoSources.value.splice(idx, 1)
}

function moveSource(idx: number, delta: number) {
  const target = idx + delta
  if (target < 0 || target >= hitokotoSources.value.length) return
  const list = [...hitokotoSources.value]
  ;[list[idx], list[target]] = [list[target], list[idx]]
  hitokotoSources.value = list
}

function latencyBadgeClass(res: QuoteProbeResult) {
  if (!res.ok) return 'bg-rose-100 text-rose-800'
  if (res.latency_ms <= 500) return 'bg-emerald-100 text-emerald-800'
  if (res.latency_ms <= 1500) return 'bg-amber-100 text-amber-800'
  return 'bg-orange-100 text-orange-800'
}

async function testSingleSource(src: QuoteSourceItem) {
  if (!src.url.trim()) {
    toast.error('请先填写该接口地址')
    return
  }
  testingId.value = src.id
  try {
    const res = await request<{ results: QuoteProbeResult[] }>('/admin/quotes/test', {
      method: 'POST',
      body: { sources: [src] },
    })
    const first = res.results?.[0]
    if (first) probeMap[src.id] = first
  } catch (err) {
    toast.error(extractErrorMessage(err, '测试请求失败'))
  } finally {
    testingId.value = ''
  }
}

async function testAllSources() {
  if (!hitokotoSources.value.length) return
  testingAll.value = true
  try {
    const res = await request<{ results: QuoteProbeResult[] }>('/admin/quotes/test', {
      method: 'POST',
      body: { sources: hitokotoSources.value },
    })
    for (const r of res.results || []) {
      probeMap[r.id] = r
    }
    const okCount = (res.results || []).filter((r) => r.ok).length
    toast.success(`测速完成：${okCount} / ${res.results.length} 个接口可用`)
  } catch (err) {
    toast.error(extractErrorMessage(err, '批量测速失败'))
  } finally {
    testingAll.value = false
  }
}

const features = reactive({
  show_home_chronicle: true,
  allow_registration: true,
  allow_comments: true,
  allow_custom_tags: true,
  review_published_body_edit: true,
  review_published_meta_edit: true,
})

const labelPresets = [
  { label: '单篇 / 文集（最自然）', single: '单篇', collection: '文集' },
  { label: '单篇 / 专栏（现代杂志风）', single: '单篇', collection: '专栏' },
  { label: '短篇 / 书卷（典雅纸书风）', single: '短篇', collection: '书卷' },
  { label: '单篇 / 合集（直白通用）', single: '单篇', collection: '合集' },
  { label: '短篇 / 连载（偏小说站）', single: '短篇', collection: '连载' },
]

function applyLabelPreset(s: string, c: string) {
  siteInfo.single_label = s
  siteInfo.collection_label = c
}

onMounted(async () => {
  try {
    const cfg = await request<Record<string, any>>('/admin/settings')
    const s = cfg.site_info || {}
    siteInfo.single_label = s.single_label || '单篇'
    siteInfo.collection_label = s.collection_label || '集'
    siteInfo.single_description = s.single_description ?? '独立成篇的短篇小说、散文与随笔，片刻即可读完。'
    siteInfo.collection_description = s.collection_description ?? '长篇连载、散文集与系列故事合集，适合慢慢翻阅。'
    siteInfo.home_page_size = Number(s.home_page_size || 10)
    siteInfo.summary_max_length = Number(s.summary_max_length || 200)
    siteInfo.launch_date = s.launch_date || '2026-12-20'
    siteInfo.enable_hitokoto = Boolean(s.enable_hitokoto ?? true)
    siteInfo.hitokoto_mode = s.hitokoto_mode === 'random' ? 'random' : 'priority'
    siteInfo.quote_refresh_hours = Math.max(1, Number(s.quote_refresh_hours || 1))
    hitokotoSources.value = Array.isArray(s.hitokoto_sources)
      ? s.hitokoto_sources.map((item: any, idx: number) => ({
          id: String(item.id || `src-${idx}`),
          name: String(item.name || ''),
          url: String(item.url || ''),
          enabled: Boolean(item.enabled ?? true),
          timeout_ms: Number(item.timeout_ms || 2200),
        }))
      : []
    const list: string[] = Array.isArray(s.chronicle_presets) ? s.chronicle_presets : []
    presetsText.value = list.join('\n')
    Object.assign(features, cfg.features || {})
    loaded.value = true
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
})

async function save() {
  saving.value = true
  try {
    await request('/admin/settings', {
      method: 'PUT',
      body: {
        site_info: {
          ...siteInfo,
          hitokoto_sources: hitokotoSources.value
            .filter((s) => s.url.trim())
            .map((s) => ({
              id: s.id,
              name: s.name.trim() || '自定义语录接口',
              url: s.url.trim(),
              enabled: Boolean(s.enabled),
              timeout_ms: Math.max(500, Math.min(8000, Number(s.timeout_ms || 2200))),
            })),
          chronicle_presets: parsedPresets.value,
        },
        features: { ...features },
      },
    })
    await fetchSiteConfig(true)
    toast.success('展示与功能设置已保存')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    saving.value = false
  }
}
</script>
