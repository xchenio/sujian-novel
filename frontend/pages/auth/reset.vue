<template>
  <div class="mx-auto max-w-md py-6 sm:py-12">
    <div class="rounded-2xl border border-paper-300 bg-white p-6 shadow-xs sm:p-8">
      <div class="mb-6 text-center">
        <h1 class="font-serif text-2xl font-semibold text-ink-900">重置密码</h1>
        <p class="mt-1.5 text-xs text-ink-500">通过注册邮箱验证码重设新密码</p>
      </div>

      <form class="space-y-4" @submit.prevent="onSubmit">
        <input
          v-model="honeypotWebsite"
          type="text"
          name="website"
          tabindex="-1"
          autocomplete="off"
          aria-hidden="true"
          class="pointer-events-none fixed -left-[9999px] h-0 w-0 opacity-0"
        />

        <HumanVerify ref="verifyRef" scene="register" />

        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">注册邮箱</label>
          <div class="flex gap-2">
            <input
              v-model="email"
              type="email"
              required
              placeholder="you@example.com"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <button
              type="button"
              :disabled="sending || countdown > 0 || !email"
              class="shrink-0 rounded-xl border border-paper-300 bg-paper-50 px-3.5 text-xs font-medium text-ink-800 hover:border-ink-900 disabled:opacity-50"
              @click="sendCode"
            >
              {{ countdown > 0 ? `${countdown}s` : '发验证码' }}
            </button>
          </div>
          <div v-if="devCodeHint" class="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
            本地开发验证码：<strong class="font-mono">{{ devCodeHint }}</strong>
          </div>
        </div>

        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">验证码</label>
          <input
            v-model="code"
            type="text"
            required
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">新密码（至少 8 位）</label>
          <input
            v-model="newPassword"
            type="password"
            required
            minlength="8"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-xl bg-ink-900 py-2.5 text-sm font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
        >
          {{ loading ? '提交中...' : '确认重置密码' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
const router = useRouter()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const email = ref('')
const code = ref('')
const newPassword = ref('')
const honeypotWebsite = ref('')
const verifyRef = ref<{
  isActive: boolean
  isReady: boolean
  getPayload: () => { captcha_token?: string; captcha_answer?: string }
  reset: () => void
} | null>(null)
const sending = ref(false)
const loading = ref(false)
const countdown = ref(0)
const devCodeHint = ref('')

async function sendCode() {
  if (!email.value.trim()) return
  if (verifyRef.value?.isActive && !verifyRef.value?.isReady) {
    toast.error('请先完成人机安全验证')
    return
  }
  sending.value = true
  try {
    const captchaPayload = verifyRef.value?.getPayload() || {}
    const res = await request<{ message: string; dev_code?: string }>('/auth/send-code', {
      method: 'POST',
      body: {
        email: email.value.trim(),
        purpose: 'reset_password',
        website: honeypotWebsite.value,
        ...captchaPayload,
      },
    })
    toast.success(res.message)
    if (res.dev_code) {
      devCodeHint.value = res.dev_code
      code.value = res.dev_code
    }
    verifyRef.value?.reset()
    countdown.value = 60
    const t = setInterval(() => {
      countdown.value -= 1
      if (countdown.value <= 0) clearInterval(t)
    }, 1000)
  } catch (err) {
    toast.error(extractErrorMessage(err))
    verifyRef.value?.reset()
  } finally {
    sending.value = false
  }
}

async function onSubmit() {
  loading.value = true
  try {
    await request('/auth/reset-password', {
      method: 'POST',
      body: { email: email.value.trim(), code: code.value.trim(), new_password: newPassword.value },
    })
    toast.success('密码重置成功，请重新登录')
    router.push('/auth/login')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}
</script>
