<template>
  <div v-if="isActive" class="space-y-1.5">
    <label v-if="!compact" class="block text-xs font-medium text-ink-700">
      人机安全验证
    </label>

    <!-- Built-in Lightweight SVG Arithmetic Captcha -->
    <div v-if="effectiveProvider === 'math'" class="flex flex-wrap items-center gap-2">
      <button
        type="button"
        title="点击刷新算术验证码"
        class="relative flex h-[42px] w-[136px] shrink-0 items-center justify-center overflow-hidden rounded-xl border border-paper-300 bg-paper-50 transition hover:border-ink-900"
        @click="refreshMath"
      >
        <img
          v-if="svgDataUri"
          :src="svgDataUri"
          alt="算术验证码"
          class="h-full w-full select-none object-contain"
        />
        <span v-else class="text-[11px] text-ink-400">{{ loadingMath ? '加载中...' : '点击获取' }}</span>
      </button>

      <input
        v-model="answer"
        type="text"
        inputmode="numeric"
        maxlength="12"
        autocomplete="off"
        placeholder="输入计算结果"
        class="min-w-[120px] flex-1 rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm text-ink-900 placeholder:text-ink-400 focus:border-ink-900 focus:bg-white focus:outline-none"
      />

      <button
        type="button"
        title="换一题"
        class="inline-flex h-[38px] w-[38px] shrink-0 items-center justify-center rounded-xl border border-paper-300 bg-white text-ink-500 transition hover:border-ink-900 hover:text-ink-900"
        @click="refreshMath"
      >
        <RefreshCw class="h-3.5 w-3.5" :class="loadingMath ? 'animate-spin' : ''" />
      </button>
    </div>

    <!-- Cloudflare Turnstile Widget -->
    <div v-else-if="effectiveProvider === 'turnstile'" class="space-y-1">
      <div ref="turnstileEl" class="min-h-[65px]" />
      <p v-if="turnstileError" class="text-[11px] text-rose-600">{{ turnstileError }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { RefreshCw } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    scene: 'register' | 'comment'
    compact?: boolean
  }>(),
  {
    compact: false,
  },
)

const { security, fetchSiteConfig } = useSiteConfig()
const { request } = useApi()

const mathToken = ref('')
const svgDataUri = ref('')
const answer = ref('')
const loadingMath = ref(false)

const turnstileEl = ref<HTMLElement | null>(null)
const turnstileToken = ref('')
const turnstileWidgetId = ref<string | null>(null)
const turnstileError = ref('')

const isActive = computed(() => {
  const s = security.value
  if (!s || s.captcha_provider === 'none') return false
  return props.scene === 'register' ? Boolean(s.captcha_on_register) : Boolean(s.captcha_on_comment)
})

const effectiveProvider = computed<'none' | 'math' | 'turnstile'>(() => {
  if (!isActive.value) return 'none'
  if (security.value.captcha_provider === 'turnstile' && security.value.turnstile_site_key) {
    return 'turnstile'
  }
  return 'math'
})

const isReady = computed(() => {
  if (!isActive.value) return true
  if (effectiveProvider.value === 'turnstile') {
    return Boolean(turnstileToken.value)
  }
  return Boolean(mathToken.value && answer.value.trim())
})

async function refreshMath() {
  if (loadingMath.value) return
  loadingMath.value = true
  answer.value = ''
  try {
    const res = await request<{ token: string; svg_data_uri: string }>('/public/captcha', {}, false)
    mathToken.value = res.token
    svgDataUri.value = res.svg_data_uri
  } catch {
    mathToken.value = ''
    svgDataUri.value = ''
  } finally {
    loadingMath.value = false
  }
}

function loadTurnstileScript(): Promise<void> {
  if (typeof window === 'undefined') return Promise.resolve()
  if ((window as any).turnstile) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-cf-turnstile="1"]')
    if (existing) {
      existing.addEventListener('load', () => resolve(), { once: true })
      existing.addEventListener('error', () => reject(new Error('load failed')), { once: true })
      return
    }
    const script = document.createElement('script')
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
    script.async = true
    script.defer = true
    script.dataset.cfTurnstile = '1'
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('Turnstile script failed to load'))
    document.head.appendChild(script)
  })
}

async function mountTurnstile() {
  if (typeof window === 'undefined') return
  const siteKey = security.value.turnstile_site_key
  if (!siteKey) return
  turnstileError.value = ''
  turnstileToken.value = ''
  try {
    await loadTurnstileScript()
    await nextTick()
    const ts = (window as any).turnstile
    if (!ts || !turnstileEl.value) return
    if (turnstileWidgetId.value) {
      try {
        ts.remove(turnstileWidgetId.value)
      } catch {
        // ignore
      }
      turnstileWidgetId.value = null
    }
    turnstileWidgetId.value = ts.render(turnstileEl.value, {
      sitekey: siteKey,
      theme: 'light',
      size: props.compact ? 'compact' : 'normal',
      callback: (token: string) => {
        turnstileToken.value = token
        turnstileError.value = ''
      },
      'expired-callback': () => {
        turnstileToken.value = ''
      },
      'error-callback': () => {
        turnstileToken.value = ''
        turnstileError.value = '人机验证加载异常，请检查网络或刷新页面'
      },
    })
  } catch {
    turnstileError.value = 'Cloudflare Turnstile 脚本加载失败，请刷新重试'
  }
}

async function initChallenge() {
  if (!isActive.value) return
  if (effectiveProvider.value === 'turnstile') {
    await mountTurnstile()
  } else {
    await refreshMath()
  }
}

function reset() {
  if (!isActive.value) return
  if (effectiveProvider.value === 'turnstile') {
    turnstileToken.value = ''
    const ts = typeof window !== 'undefined' ? (window as any).turnstile : null
    if (ts && turnstileWidgetId.value) {
      try {
        ts.reset(turnstileWidgetId.value)
      } catch {
        mountTurnstile()
      }
    } else {
      mountTurnstile()
    }
  } else {
    refreshMath()
  }
}

function getPayload(): { captcha_token?: string; captcha_answer?: string } {
  if (!isActive.value) return {}
  if (effectiveProvider.value === 'turnstile') {
    return { captcha_token: turnstileToken.value }
  }
  return {
    captcha_token: mathToken.value,
    captcha_answer: answer.value.trim(),
  }
}

onMounted(async () => {
  await fetchSiteConfig()
  await initChallenge()
})

watch(effectiveProvider, () => {
  initChallenge()
})

onBeforeUnmount(() => {
  const ts = typeof window !== 'undefined' ? (window as any).turnstile : null
  if (ts && turnstileWidgetId.value) {
    try {
      ts.remove(turnstileWidgetId.value)
    } catch {
      // ignore
    }
  }
})

defineExpose({
  isActive,
  isReady,
  getPayload,
  reset,
})
</script>
