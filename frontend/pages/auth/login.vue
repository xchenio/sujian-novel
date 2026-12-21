<template>
  <div class="mx-auto max-w-md py-4 sm:py-8">
    <div class="rounded-2xl border border-paper-300 bg-white p-6 shadow-xs sm:p-8">
      <div class="mb-6 text-center">
        <h1 class="font-serif text-2xl font-semibold text-ink-900">欢迎回到素笺</h1>
        <p class="mt-1.5 text-xs text-ink-500">使用邮箱登录你的作者或管理账号</p>
      </div>

      <form class="space-y-4" @submit.prevent="onSubmit">
        <div>
          <label class="mb-1.5 block text-xs font-medium text-ink-700">邮箱</label>
          <input
            v-model="email"
            type="email"
            required
            autocomplete="email"
            placeholder="you@example.com"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <div class="mb-1.5 flex items-center justify-between">
            <label class="text-xs font-medium text-ink-700">密码</label>
            <NuxtLink to="/auth/reset" class="text-xs text-ink-500 hover:text-ink-900">忘记密码？</NuxtLink>
          </div>
          <input
            v-model="password"
            type="password"
            required
            autocomplete="current-password"
            placeholder="请输入密码"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-xl bg-ink-900 py-2.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </form>

      <div class="mt-5 text-center text-xs text-ink-500">
        还没有账号？
        <NuxtLink to="/auth/register" class="font-medium text-ink-900 underline underline-offset-2">
          邮箱注册成为作者
        </NuxtLink>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const route = useRoute()
const router = useRouter()
const { login } = useAuth()
const { extractErrorMessage } = useApi()
const toast = useToast()

const email = ref('')
const password = ref('')
const loading = ref(false)

async function onSubmit() {
  loading.value = true
  try {
    const u = await login(email.value.trim(), password.value)
    toast.success(`欢迎回来，${u.nickname}`)
    const redirect = (route.query.redirect as string) || (u.role === 'super_admin' ? '/admin' : '/studio')
    router.push(redirect)
  } catch (err) {
    toast.error(extractErrorMessage(err, '登录失败'))
  } finally {
    loading.value = false
  }
}
</script>
