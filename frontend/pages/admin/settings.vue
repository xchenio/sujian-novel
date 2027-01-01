<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">基础与备案</h1>
      <p class="mt-1 text-xs text-ink-500">管理站点名称、简介、首页公告、页脚版权以及网站备案信息</p>
    </div>

    <form v-if="loaded" class="space-y-5" @submit.prevent="save">
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <h2 class="text-sm font-semibold text-ink-900">站点基础信息</h2>
        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">站点名称（顶栏与浏览器标题）</label>
            <input
              v-model="siteInfo.site_name"
              type="text"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">副标题 / Slogan</label>
            <input
              v-model="siteInfo.tagline"
              type="text"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">首页主标题（独立自定义，留空则显示站点名称）</label>
            <input
              v-model="siteInfo.hero_title"
              type="text"
              placeholder="例如：纸短情长，慢读人间"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">首页顶部小标语（留空则隐藏）</label>
            <input
              v-model="siteInfo.hero_eyebrow"
              type="text"
              placeholder="例如：MODERN LITERARY SPACE"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>
        <div>
          <label class="mb-1 block text-xs text-ink-600">站点简介（用于首页描述与 SEO）</label>
          <input
            v-model="siteInfo.description"
            type="text"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">站点规范域名（Canonical URL，上线建议填写）</label>
            <input
              v-model="siteInfo.site_url"
              type="url"
              placeholder="例如：https://novel.example.com"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">SEO 关键词（英文逗号分隔）</label>
            <input
              v-model="siteInfo.seo_keywords"
              type="text"
              placeholder="现代文学,原创小说,短篇小说,连载集"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-3 rounded-xl border border-paper-200 bg-paper-50/70 px-3.5 py-2 text-xs text-ink-500">
          <span>搜索引擎入口已自动生成：</span>
          <a href="/sitemap.xml" target="_blank" class="font-mono text-ink-800 underline underline-offset-2 hover:text-accent-600">
            /sitemap.xml
          </a>
          <span class="text-paper-300">|</span>
          <a href="/robots.txt" target="_blank" class="font-mono text-ink-800 underline underline-offset-2 hover:text-accent-600">
            /robots.txt
          </a>
        </div>
        <div>
          <label class="mb-1 block text-xs text-ink-600">首页顶部公告（留空则不显示）</label>
          <textarea
            v-model="siteInfo.announcement"
            rows="2"
            placeholder="例如：欢迎新老作者投稿，每周精选将在首页展示。"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <div>
          <label class="mb-1 block text-xs text-ink-600">页脚版权文案</label>
          <input
            v-model="siteInfo.footer_text"
            type="text"
            placeholder="例如：素笺文学 · 安静阅读，自由写作"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
      </section>

      <!-- Custom Site Logo (Text or Image) -->
      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-sm font-semibold text-ink-900">站点图标（Logo）</h2>
            <p class="mt-0.5 text-xs text-ink-400">支持自定义单字/双字印章，或上传图片作为网站图标（同步用于顶栏与浏览器标签页）</p>
          </div>
          <!-- Live Brand Preview -->
          <div class="inline-flex items-center gap-2 rounded-xl border border-paper-200 bg-paper-50 px-3.5 py-1.5 font-serif text-base font-semibold text-ink-900">
            <SiteLogo
              size="md"
              :logo-type="siteInfo.logo_type"
              :logo-text="siteInfo.logo_text"
              :logo-image-url="siteInfo.logo_image_url"
              :site-name="siteInfo.site_name"
            />
            <span>{{ siteInfo.site_name || '素笺文学' }}</span>
          </div>
        </div>

        <div class="inline-flex rounded-xl bg-paper-200/80 p-1 text-xs font-medium">
          <button
            type="button"
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="siteInfo.logo_type === 'text' ? 'bg-white text-ink-900 shadow-xs' : 'text-ink-500 hover:text-ink-900'"
            @click="siteInfo.logo_type = 'text'"
          >
            自定义文字
          </button>
          <button
            type="button"
            class="rounded-lg px-3.5 py-1.5 transition"
            :class="siteInfo.logo_type === 'image' ? 'bg-white text-ink-900 shadow-xs' : 'text-ink-500 hover:text-ink-900'"
            @click="siteInfo.logo_type = 'image'"
          >
            自定义图片
          </button>
        </div>

        <div v-if="siteInfo.logo_type === 'text'" class="max-w-xs">
          <label class="mb-1 block text-xs text-ink-600">图标文字（1～2 个字，留空自动取站名首字）</label>
          <input
            v-model="siteInfo.logo_text"
            type="text"
            maxlength="2"
            placeholder="例如：笺 / 墨 / 书"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div v-else class="flex items-center gap-4 rounded-xl border border-dashed border-paper-300 bg-paper-50/70 p-3.5">
          <div class="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-paper-300 bg-white">
            <SmartImg
              v-if="siteInfo.logo_image_url"
              :src="siteInfo.logo_image_url"
              alt="图标预览"
              class="h-full w-full object-contain"
            />
            <span v-else class="text-[11px] text-ink-400">未上传</span>
          </div>
          <div class="space-y-1.5">
            <div class="flex flex-wrap items-center gap-2">
              <label class="inline-flex cursor-pointer items-center rounded-lg border border-paper-300 bg-white px-3 py-1.5 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900">
                <span>{{ uploadingLogo ? '上传优化中...' : siteInfo.logo_image_url ? '更换图标图片' : '选择图标图片' }}</span>
                <input type="file" accept="image/*" class="hidden" :disabled="uploadingLogo" @change="onLogoUpload" />
              </label>
              <button
                v-if="siteInfo.logo_image_url"
                type="button"
                class="rounded-lg px-2.5 py-1.5 text-xs text-ink-400 hover:bg-rose-50 hover:text-rose-600"
                @click="siteInfo.logo_image_url = ''"
              >
                清除图片
              </button>
            </div>
            <p class="text-[11px] text-ink-400">推荐正方形 PNG（支持透明底）或 JPG / WebP，最大 2MB，自动优化为 256×256。</p>
          </div>
        </div>

        <!-- Dedicated Browser Tab Favicon -->
        <div class="space-y-3 border-t border-paper-200 pt-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 class="text-xs font-semibold text-ink-900">浏览器标签页小图标（Favicon）</h3>
              <p class="mt-0.5 text-[11px] text-ink-400">
                可单独上传自定义图片；留空时自动跟随上方站点图标（图片 Logo 同步显示，文字 Logo 自动生成墨色印章图标）
              </p>
            </div>
            <!-- Mini Browser Tab Preview -->
            <div class="inline-flex max-w-[240px] items-center gap-2 rounded-t-xl border border-b-0 border-paper-300 bg-paper-100/90 px-3 py-1.5 text-xs text-ink-700">
              <div class="flex h-4 w-4 shrink-0 items-center justify-center overflow-hidden rounded-[4px]">
                <SmartImg
                  v-if="siteInfo.favicon_url"
                  :src="siteInfo.favicon_url"
                  alt="Favicon 预览"
                  class="h-full w-full object-contain"
                />
                <SmartImg
                  v-else-if="siteInfo.logo_type === 'image' && siteInfo.logo_image_url"
                  :src="siteInfo.logo_image_url"
                  alt="Logo 同步预览"
                  class="h-full w-full object-contain"
                />
                <span
                  v-else
                  class="inline-flex h-4 w-4 items-center justify-center rounded-[4px] bg-ink-900 font-serif text-[9px] font-semibold leading-none text-paper-50"
                >
                  {{ (siteInfo.logo_text || siteInfo.site_name || '笺').slice(0, 1) }}
                </span>
              </div>
              <span class="truncate text-[11px] font-medium text-ink-800">
                {{ siteInfo.site_name || '素笺文学' }} · {{ siteInfo.tagline || '安静阅读' }}
              </span>
            </div>
          </div>

          <div class="flex items-center gap-4 rounded-xl border border-dashed border-paper-300 bg-paper-50/70 p-3.5">
            <div class="flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-paper-300 bg-white">
              <SmartImg
                v-if="siteInfo.favicon_url"
                :src="siteInfo.favicon_url"
                alt="Favicon 预览"
                class="h-8 w-8 object-contain"
              />
              <span v-else class="text-[10px] text-ink-400">跟随 Logo</span>
            </div>
            <div class="space-y-1.5">
              <div class="flex flex-wrap items-center gap-2">
                <label class="inline-flex cursor-pointer items-center rounded-lg border border-paper-300 bg-white px-3 py-1.5 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900">
                  <span>{{ uploadingFavicon ? '上传优化中...' : siteInfo.favicon_url ? '更换浏览器小图标' : '上传独立 Favicon' }}</span>
                  <input
                    type="file"
                    accept="image/png,image/x-icon,image/vnd.microsoft.icon,image/jpeg,image/webp,.ico"
                    class="hidden"
                    :disabled="uploadingFavicon"
                    @change="onFaviconUpload"
                  />
                </label>
                <button
                  v-if="siteInfo.favicon_url"
                  type="button"
                  class="rounded-lg px-2.5 py-1.5 text-xs text-ink-400 hover:bg-rose-50 hover:text-rose-600"
                  @click="siteInfo.favicon_url = ''"
                >
                  恢复跟随 Logo
                </button>
              </div>
              <p class="text-[11px] text-ink-400">支持 PNG / ICO / JPG / WebP（最大 2MB），自动居中优化为 128×128 透明底 PNG，兼容全部浏览器与收藏夹。</p>
            </div>
          </div>
        </div>
      </section>

      <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">网站备案号</h2>
          <p class="mt-0.5 text-xs text-ink-400">填写后将自动在全站底部居中展示，并附带工信部 / 公安部备案查询链接</p>
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs text-ink-600">ICP 备案号</label>
            <input
              v-model="siteInfo.icp_number"
              type="text"
              placeholder="例如：京ICP备2026000001号-1"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs text-ink-600">公安联网备案号（选填）</label>
            <input
              v-model="siteInfo.public_security_number"
              type="text"
              placeholder="例如：京公网安备 11010502000001号"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>
      </section>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-ink-900 px-6 py-2.5 text-sm font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
        >
          {{ saving ? '保存中...' : '保存基础与备案设置' }}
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
const uploadingLogo = ref(false)
const uploadingFavicon = ref(false)

const siteInfo = reactive({
  site_name: '',
  site_url: '',
  seo_keywords: '',
  hero_eyebrow: 'MODERN LITERARY SPACE',
  hero_title: '',
  tagline: '',
  description: '',
  announcement: '',
  footer_text: '',
  icp_number: '',
  public_security_number: '',
  logo_type: 'text' as 'text' | 'image',
  logo_text: '笺',
  logo_image_url: '',
  favicon_url: '',
})

async function onLogoUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploadingLogo.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await request<{ url: string; qiniu_synced?: boolean; storage?: string }>('/admin/uploads/logo', {
      method: 'POST',
      body: fd,
    })
    siteInfo.logo_image_url = res.url
    siteInfo.logo_type = 'image'
    toast.success(
      res.qiniu_synced
        ? '图标已双存至本地与七牛云，记得点击底部「保存基础与备案设置」生效'
        : res.storage === 'local_fallback'
          ? '图标已保存至本地（七牛云暂不可用，已自动兜底），记得点击保存生效'
          : '图标已上传，记得点击底部「保存基础与备案设置」生效',
    )
  } catch (err) {
    toast.error(extractErrorMessage(err, '图标上传失败'))
  } finally {
    uploadingLogo.value = false
    input.value = ''
  }
}

async function onFaviconUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploadingFavicon.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await request<{ url: string; qiniu_synced?: boolean; storage?: string }>('/admin/uploads/favicon', {
      method: 'POST',
      body: fd,
    })
    siteInfo.favicon_url = res.url
    toast.success(
      res.qiniu_synced
        ? '浏览器图标已双存至本地与七牛云，点击底部「保存基础与备案设置」立即生效'
        : res.storage === 'local_fallback'
          ? '浏览器图标已保存至本地（七牛云暂不可用，已自动兜底），点击保存立即生效'
          : '浏览器图标已上传，点击底部「保存基础与备案设置」立即生效',
    )
  } catch (err) {
    toast.error(extractErrorMessage(err, '浏览器图标上传失败'))
  } finally {
    uploadingFavicon.value = false
    input.value = ''
  }
}

onMounted(async () => {
  try {
    const cfg = await request<Record<string, any>>('/admin/settings')
    const s = cfg.site_info || {}
    siteInfo.site_name = s.site_name || ''
    siteInfo.site_url = s.site_url || ''
    siteInfo.seo_keywords = s.seo_keywords || ''
    siteInfo.hero_eyebrow = s.hero_eyebrow ?? 'MODERN LITERARY SPACE'
    siteInfo.hero_title = s.hero_title || ''
    siteInfo.tagline = s.tagline || ''
    siteInfo.description = s.description || ''
    siteInfo.announcement = s.announcement || ''
    siteInfo.footer_text = s.footer_text || ''
    siteInfo.icp_number = s.icp_number || ''
    siteInfo.public_security_number = s.public_security_number || ''
    siteInfo.logo_type = s.logo_type === 'image' ? 'image' : 'text'
    siteInfo.logo_text = s.logo_text ?? '笺'
    siteInfo.logo_image_url = s.logo_image_url || ''
    siteInfo.favicon_url = s.favicon_url || ''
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
      body: { site_info: { ...siteInfo } },
    })
    await fetchSiteConfig(true)
    toast.success('基础与备案设置已保存')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    saving.value = false
  }
}
</script>
