<template>
  <div class="mx-auto max-w-md py-3 sm:py-6">
    <div class="rounded-2xl border border-paper-300 bg-white p-6 shadow-xs sm:p-8">
      <div class="mb-6 text-center">
        <h1 class="font-serif text-2xl font-semibold text-ink-900">注册成为作者</h1>
        <p class="mt-1.5 text-xs text-ink-500">通过邮箱验证注册，即可发表评论、保存草稿与投稿</p>
      </div>

      <form class="space-y-4" @submit.prevent="onSubmit">
        <!-- Invisible anti-bot honeypot field -->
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
          <label class="mb-1.5 block text-xs font-medium text-ink-700">邮箱地址</label>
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
              :disabled="sendingCode || countdown > 0 || !email"
              class="shrink-0 rounded-xl border border-paper-300 bg-paper-50 px-3.5 text-xs font-medium text-ink-800 transition hover:border-ink-900 disabled:opacity-50"
              @click="sendCode"
            >
              {{ countdown > 0 ? `${countdown}s` : sendingCode ? '发送中' : '获取验证码' }}
            </button>
          </div>
          <div
            v-if="devCodeHint"
            class="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900"
          >
            本地开发模式（未配置 SMTP）验证码：<strong class="font-mono tracking-wider">{{ devCodeHint }}</strong>
          </div>
        </div>

        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">邮箱验证码</label>
          <input
            v-model="code"
            type="text"
            required
            maxlength="10"
            placeholder="请输入 6 位验证码"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm tracking-widest focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">笔名 / 昵称</label>
          <input
            v-model="nickname"
            type="text"
            required
            maxlength="40"
            placeholder="将在作品与评论中展示"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">设置密码（至少 8 位）</label>
          <input
            v-model="password"
            type="password"
            required
            minlength="8"
            placeholder="请输入 8 位以上密码"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-xl bg-ink-900 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ loading ? '注册中...' : '完成注册' }}
        </button>
      </form>

      <div class="mt-5 text-center text-xs text-ink-500">
        已有账号？
        <NuxtLink to="/auth/login" class="font-medium text-ink-900 underline underline-offset-2">直接登录</NuxtLink>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const router = useRouter()
const { register } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const email = ref('')
const code = ref('')
const nickname = ref('')
const password = ref('')
const honeypotWebsite = ref('')
const verifyRef = ref<{
  isActive: boolean
  isReady: boolean
  getPayload: () => { captcha_token?: string; captcha_answer?: string }
  reset: () => void
} | null>(null)
const sendingCode = ref(false)
const loading = ref(false)
const countdown = ref(0)
const devCodeHint = ref('')
let timer: ReturnType<typeof setInterval> | null = null

async function sendCode() {
  if (!email.value.trim()) return
  if (verifyRef.value?.isActive && !verifyRef.value?.isReady) {
    toast.error('请先完成人机安全验证')
    return
  }
  sendingCode.value = true
  try {
    const captchaPayload = verifyRef.value?.getPayload() || {}
    const res = await request<{ message: string; dev_code?: string }>('/auth/send-code', {
      method: 'POST',
      body: {
        email: email.value.trim(),
        purpose: 'register',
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
    timer = setInterval(() => {
      countdown.value -= 1
      if (countdown.value <= 0 && timer) {
        clearInterval(timer)
        timer = null
      }
    }, 1000)
  } catch (err) {
    toast.error(extractErrorMessage(err, '验证码发送失败'))
    verifyRef.value?.reset()
  } finally {
    sendingCode.value = false
  }
}

async function onSubmit() {
  loading.value = true
  try {
    await register({
      email: email.value.trim(),
      code: code.value.trim(),
      nickname: nickname.value.trim(),
      password: password.value,
      website: honeypotWebsite.value,
    })
    toast.success('注册成功，你现在已是作者身份')
    router.push('/studio')
  } catch (err) {
    toast.error(extractErrorMessage(err, '注册失败'))
  } finally {
    loading.value = false
  }
}

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>
