<template>
  <div class="mx-auto max-w-3xl space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">个人中心</h1>
        <p class="mt-1 text-xs text-ink-500">管理个人资料、修改登录密码、换绑邮箱与查看活跃登录设备</p>
      </div>
      <NuxtLink
        v-if="user"
        :to="`/author/${user.id}`"
        class="rounded-xl border border-paper-300 bg-white px-3.5 py-1.5 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:text-ink-900"
      >
        查看我的公开主页 →
      </NuxtLink>
    </div>

    <!-- Account Identity Banner -->
    <section v-if="user" class="flex flex-col gap-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
      <div class="flex items-center gap-4">
        <div class="relative h-16 w-16 shrink-0 overflow-hidden rounded-full border border-paper-300 bg-paper-200">
          <SmartImg
            v-if="user.avatar_url"
            :src="user.avatar_url"
            :alt="user.nickname"
            class="h-full w-full object-cover"
          />
          <div
            v-else
            class="flex h-full w-full items-center justify-center font-serif text-xl font-semibold text-ink-700"
          >
            {{ (user.nickname || '笺').slice(0, 1) }}
          </div>
        </div>

        <div class="min-w-0 space-y-1">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="truncate font-serif text-lg font-semibold text-ink-900">{{ user.nickname }}</h2>
            <span
              class="inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium"
              :class="roleMeta(user.role)?.color"
            >
              {{ roleMeta(user.role)?.label }}
            </span>
          </div>
          <div class="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-ink-500">
            <span class="font-mono">{{ user.email }}</span>
            <span
              v-if="user.email_verified_at"
              class="rounded-full bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700"
            >
              邮箱已验证
            </span>
            <span>· 注册于 {{ formatDate(user.created_at) }}</span>
          </div>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <label class="cursor-pointer rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-xs font-medium text-ink-800 transition hover:border-ink-900 hover:bg-white">
          <span>{{ uploadingAvatar ? '上传中...' : '更换头像' }}</span>
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            class="hidden"
            :disabled="uploadingAvatar"
            @change="onAvatarFileChange"
          />
        </label>
        <button
          v-if="user.avatar_url"
          type="button"
          class="rounded-xl border border-paper-300 bg-white px-3 py-2 text-xs text-ink-500 transition hover:border-rose-300 hover:text-rose-600"
          @click="removeAvatar"
        >
          移除头像
        </button>
      </div>
    </section>

    <!-- Featured Author Application CTA (Regular Authors Only) -->
    <section
      v-if="user && user.role === 'author'"
      class="flex flex-col justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 sm:flex-row sm:items-center"
    >
      <div class="text-xs">
        <div class="font-semibold text-amber-900">申请成为「特约作者」</div>
        <p class="mt-0.5 text-amber-800/90">通过超级管理员审批后，发布新作品与连载章节均可免审核直接上线，并获得专属身份徽章。</p>
      </div>
      <NuxtLink
        to="/studio/featured-apply"
        class="shrink-0 rounded-xl bg-amber-800 px-4 py-2 text-center text-xs font-medium text-white transition hover:bg-amber-900"
      >
        前往申请 →
      </NuxtLink>
    </section>

    <!-- Card 1: Basic Profile -->
    <form class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6" @submit.prevent="saveProfile">
      <div>
        <h2 class="text-sm font-semibold text-ink-900">1. 基本资料</h2>
        <p class="mt-0.5 text-xs text-ink-400">笔名与个人简介将展示在你的作品卡片、作者主页和读者评论区</p>
      </div>

      <div class="space-y-3.5">
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">笔名 / 昵称</label>
          <input
            v-model="profileForm.nickname"
            type="text"
            required
            maxlength="40"
            placeholder="请输入你的笔名或昵称"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <div class="mb-1 flex items-center justify-between text-xs">
            <label class="font-medium text-ink-700">个人简介（选填）</label>
            <span class="text-[11px] text-ink-400">{{ profileForm.bio.length }} / 300</span>
          </div>
          <textarea
            v-model="profileForm.bio"
            rows="3"
            maxlength="300"
            placeholder="简单介绍一下自己或常写的题材..."
            class="w-full resize-none rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2.5 text-sm leading-relaxed focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="savingProfile"
          class="rounded-xl bg-ink-900 px-5 py-2 text-xs font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ savingProfile ? '保存中...' : '保存个人资料' }}
        </button>
      </div>
    </form>

    <!-- Card 2: Change Password -->
    <form class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6" @submit.prevent="submitPassword">
      <div>
        <h2 class="text-sm font-semibold text-ink-900">2. 修改登录密码</h2>
        <p class="mt-0.5 text-xs text-ink-400">修改密码后当前设备将保持登录，其他历史登录设备会自动下线</p>
      </div>

      <div class="grid gap-3.5 sm:grid-cols-3">
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">当前密码</label>
          <input
            v-model="pwdForm.current_password"
            type="password"
            required
            autocomplete="current-password"
            placeholder="输入原密码"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">新密码（至少 8 位）</label>
          <input
            v-model="pwdForm.new_password"
            type="password"
            required
            minlength="8"
            autocomplete="new-password"
            placeholder="至少 8 位字符"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">确认新密码</label>
          <input
            v-model="pwdForm.confirm_password"
            type="password"
            required
            minlength="8"
            autocomplete="new-password"
            placeholder="再次输入新密码"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="savingPwd"
          class="rounded-xl bg-ink-900 px-5 py-2 text-xs font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ savingPwd ? '修改中...' : '确认修改密码' }}
        </button>
      </div>
    </form>

    <!-- Card 3: Change / Rebind Email -->
    <form class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6" @submit.prevent="submitEmailChange">
      <div>
        <h2 class="text-sm font-semibold text-ink-900">3. 换绑登录邮箱</h2>
        <p class="mt-0.5 text-xs text-ink-400">
          当前绑定邮箱：<span class="font-mono text-ink-700">{{ user?.email }}</span>；换绑需验证当前密码及新邮箱验证码
        </p>
      </div>

      <div class="grid gap-3.5 sm:grid-cols-2">
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">当前密码</label>
          <input
            v-model="emailForm.current_password"
            type="password"
            required
            autocomplete="current-password"
            placeholder="输入当前登录密码确认身份"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <div>
          <label class="mb-1 block text-xs font-medium text-ink-700">新邮箱地址</label>
          <div class="flex gap-2">
            <input
              v-model="emailForm.new_email"
              type="email"
              required
              placeholder="new-email@example.com"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <button
              type="button"
              :disabled="sendingEmailCode || emailCountdown > 0 || !emailForm.new_email || !emailForm.current_password"
              class="shrink-0 rounded-xl border border-paper-300 bg-paper-50 px-3 text-xs font-medium text-ink-800 transition hover:border-ink-900 disabled:opacity-50"
              @click="sendEmailCode"
            >
              {{ emailCountdown > 0 ? `${emailCountdown}s` : sendingEmailCode ? '发送中' : '发验证码' }}
            </button>
          </div>
        </div>
      </div>

      <div
        v-if="devEmailCodeHint"
        class="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-900"
      >
        本地开发模式换绑验证码：<strong class="font-mono tracking-wider">{{ devEmailCodeHint }}</strong>
      </div>

      <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div class="sm:w-64">
          <label class="mb-1 block text-xs font-medium text-ink-700">新邮箱验证码</label>
          <input
            v-model="emailForm.code"
            type="text"
            required
            maxlength="10"
            placeholder="请输入 6 位验证码"
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm tracking-widest focus:border-ink-900 focus:bg-white focus:outline-none"
          />
        </div>
        <button
          type="submit"
          :disabled="savingEmail"
          class="rounded-xl bg-ink-900 px-5 py-2 text-xs font-medium text-paper-50 transition hover:bg-ink-700 disabled:opacity-50"
        >
          {{ savingEmail ? '换绑中...' : '确认换绑邮箱' }}
        </button>
      </div>
    </form>

    <!-- Card 4: Active Login Sessions -->
    <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">4. 登录设备管理</h2>
          <p class="mt-0.5 text-xs text-ink-400">当前共有 {{ sessions.length }} 台有效登录会话，发现异常可一键下线其他设备</p>
        </div>
        <button
          v-if="sessions.length > 1"
          type="button"
          :disabled="revokingSessions"
          class="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-1.5 text-xs font-medium text-rose-700 transition hover:bg-rose-100 disabled:opacity-50"
          @click="revokeOtherSessions"
        >
          {{ revokingSessions ? '处理中...' : '退出其他所有设备' }}
        </button>
      </div>

      <div v-if="sessions.length" class="divide-y divide-paper-200 text-xs">
        <div
          v-for="s in sessions"
          :key="s.id"
          class="flex flex-col justify-between gap-1.5 py-2.5 sm:flex-row sm:items-center"
        >
          <div class="min-w-0 space-y-0.5">
            <div class="flex items-center gap-2">
              <span class="truncate font-medium text-ink-800">{{ formatUserAgent(s.user_agent) }}</span>
              <span
                v-if="s.is_current"
                class="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700"
              >
                当前设备
              </span>
            </div>
            <div class="font-mono text-[11px] text-ink-400">
              IP: {{ s.ip_address || '未知' }} · 登录于 {{ formatDate(s.created_at) }}
            </div>
          </div>
          <div class="shrink-0 text-[11px] text-ink-400">
            有效期至 {{ formatDate(s.expires_at) }}
          </div>
        </div>
      </div>
      <p v-else class="py-4 text-center text-xs text-ink-400">暂无活跃会话记录</p>
    </section>
  </div>
</template>

<script setup lang="ts">
import type { UserMe } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'auth' })

interface SessionItem {
  id: number
  user_agent: string | null
  ip_address: string | null
  created_at: string
  expires_at: string
  is_current: boolean
}

const { user, fetchMe, roleMeta } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const uploadingAvatar = ref(false)
const savingProfile = ref(false)
const savingPwd = ref(false)
const sendingEmailCode = ref(false)
const savingEmail = ref(false)
const revokingSessions = ref(false)
const emailCountdown = ref(0)
const devEmailCodeHint = ref('')
let emailTimer: ReturnType<typeof setInterval> | null = null

const profileForm = reactive({
  nickname: '',
  bio: '',
})

const pwdForm = reactive({
  current_password: '',
  new_password: '',
  confirm_password: '',
})

const emailForm = reactive({
  current_password: '',
  new_email: '',
  code: '',
})

const sessions = ref<SessionItem[]>([])

function syncFromUser(u: UserMe | null) {
  if (!u) return
  profileForm.nickname = u.nickname || ''
  profileForm.bio = u.bio || ''
}

function formatUserAgent(ua: string | null): string {
  if (!ua) return '未知浏览器设备'
  const lower = ua.toLowerCase()
  const os = lower.includes('windows')
    ? 'Windows'
    : lower.includes('iphone') || lower.includes('ipad')
      ? 'iOS'
      : lower.includes('android')
        ? 'Android'
        : lower.includes('mac os')
          ? 'macOS'
          : lower.includes('linux')
            ? 'Linux'
            : '设备'
  const browser = lower.includes('edg/')
    ? 'Edge'
    : lower.includes('chrome/')
      ? 'Chrome'
      : lower.includes('firefox/')
        ? 'Firefox'
        : lower.includes('safari/')
          ? 'Safari'
          : '浏览器'
  return `${os} · ${browser}`
}

async function loadSessions() {
  try {
    sessions.value = await request<SessionItem[]>('/auth/sessions')
  } catch {
    sessions.value = []
  }
}

onMounted(async () => {
  const me = await fetchMe(true)
  syncFromUser(me)
  await loadSessions()
})

async function onAvatarFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploadingAvatar.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await request<{ url: string; user: UserMe }>('/auth/me/avatar', {
      method: 'POST',
      body: fd,
    })
    user.value = res.user
    toast.success('头像已更新')
  } catch (err) {
    toast.error(extractErrorMessage(err, '头像上传失败'))
  } finally {
    uploadingAvatar.value = false
    input.value = ''
  }
}

async function removeAvatar() {
  try {
    const updated = await request<UserMe>('/auth/me', {
      method: 'PATCH',
      body: { avatar_url: '' },
    })
    user.value = updated
    toast.success('已移除自定义头像')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function saveProfile() {
  if (!profileForm.nickname.trim()) {
    toast.error('笔名/昵称不能为空')
    return
  }
  savingProfile.value = true
  try {
    const updated = await request<UserMe>('/auth/me', {
      method: 'PATCH',
      body: {
        nickname: profileForm.nickname.trim(),
        bio: profileForm.bio.trim(),
      },
    })
    user.value = updated
    syncFromUser(updated)
    toast.success('个人资料已保存')
  } catch (err) {
    toast.error(extractErrorMessage(err, '保存失败'))
  } finally {
    savingProfile.value = false
  }
}

async function submitPassword() {
  if (pwdForm.new_password.length < 8) {
    toast.error('新密码长度至少需要 8 位')
    return
  }
  if (pwdForm.new_password !== pwdForm.confirm_password) {
    toast.error('两次输入的新密码不一致')
    return
  }
  savingPwd.value = true
  try {
    const res = await request<{ message: string }>('/auth/change-password', {
      method: 'POST',
      body: {
        current_password: pwdForm.current_password,
        new_password: pwdForm.new_password,
      },
    })
    pwdForm.current_password = ''
    pwdForm.new_password = ''
    pwdForm.confirm_password = ''
    toast.success(res.message)
    await loadSessions()
  } catch (err) {
    toast.error(extractErrorMessage(err, '密码修改失败'))
  } finally {
    savingPwd.value = false
  }
}

async function sendEmailCode() {
  if (!emailForm.current_password || !emailForm.new_email.trim()) return
  sendingEmailCode.value = true
  try {
    const res = await request<{ message: string; dev_code?: string }>('/auth/change-email/send-code', {
      method: 'POST',
      body: {
        current_password: emailForm.current_password,
        new_email: emailForm.new_email.trim(),
      },
    })
    toast.success(res.message)
    if (res.dev_code) {
      devEmailCodeHint.value = res.dev_code
      emailForm.code = res.dev_code
    }
    emailCountdown.value = 60
    emailTimer = setInterval(() => {
      emailCountdown.value -= 1
      if (emailCountdown.value <= 0 && emailTimer) {
        clearInterval(emailTimer)
        emailTimer = null
      }
    }, 1000)
  } catch (err) {
    toast.error(extractErrorMessage(err, '验证码发送失败'))
  } finally {
    sendingEmailCode.value = false
  }
}

async function submitEmailChange() {
  savingEmail.value = true
  try {
    const updated = await request<UserMe>('/auth/change-email/confirm', {
      method: 'POST',
      body: {
        current_password: emailForm.current_password,
        new_email: emailForm.new_email.trim(),
        code: emailForm.code.trim(),
      },
    })
    user.value = updated
    emailForm.current_password = ''
    emailForm.new_email = ''
    emailForm.code = ''
    devEmailCodeHint.value = ''
    toast.success('登录邮箱换绑成功')
  } catch (err) {
    toast.error(extractErrorMessage(err, '换绑邮箱失败'))
  } finally {
    savingEmail.value = false
  }
}

async function revokeOtherSessions() {
  revokingSessions.value = true
  try {
    const res = await request<{ message: string }>('/auth/sessions/revoke-others', {
      method: 'POST',
    })
    toast.success(res.message)
    await loadSessions()
  } catch (err) {
    toast.error(extractErrorMessage(err, '操作失败'))
  } finally {
    revokingSessions.value = false
  }
}

onBeforeUnmount(() => {
  if (emailTimer) clearInterval(emailTimer)
})
</script>
