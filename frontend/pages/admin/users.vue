<template>
  <div class="space-y-6">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">用户与身份管理</h1>
      <p class="mt-1 text-xs text-ink-500">管理全站注册用户身份（作者 / 特约作者 / 编辑 / 超级管理员）及账号启用状态</p>
    </div>

    <!-- Search & Role Filter -->
    <div class="flex flex-wrap items-center gap-2.5 rounded-2xl border border-paper-300/80 bg-white p-4">
      <input
        v-model="q"
        type="search"
        placeholder="搜索昵称或邮箱..."
        class="min-w-[200px] flex-1 rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
        @keyup.enter="loadUsers"
      />
      <select
        v-model="roleFilter"
        class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
        @change="loadUsers"
      >
        <option value="">全部身份</option>
        <option value="author">作者</option>
        <option value="featured_author">特约作者</option>
        <option value="editor">编辑</option>
        <option value="super_admin">超级管理员</option>
      </select>
      <button class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50" @click="loadUsers">
        查询
      </button>
    </div>

    <!-- Users List -->
    <div class="overflow-hidden rounded-2xl border border-paper-300/80 bg-white">
      <div class="divide-y divide-paper-200">
        <div
          v-for="u in users"
          :key="u.id"
          class="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center"
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-medium text-ink-900">{{ u.nickname }}</span>
              <span class="rounded-full border px-2 py-0.5 text-[11px]" :class="roleMeta(u.role)?.color">
                {{ roleMeta(u.role)?.label }}
              </span>
              <span v-if="!u.is_active" class="rounded-full bg-rose-100 px-2 py-0.5 text-[11px] text-rose-700">
                已停用
              </span>
            </div>
            <div class="mt-1 text-xs text-ink-400">
              {{ u.email }} · 作品 {{ u.work_count }} 部 · 注册于 {{ formatDate(u.created_at) }}
            </div>
          </div>

          <div class="flex shrink-0 flex-wrap items-center gap-2 text-xs">
            <select
              :value="u.role"
              :disabled="u.id === currentUser?.id"
              class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1.5 text-xs focus:border-ink-900 focus:outline-none disabled:opacity-50"
              @change="changeRole(u, ($event.target as HTMLSelectElement).value as UserRole)"
            >
              <option value="author">作者（投稿需审）</option>
              <option value="featured_author">特约作者（免审直出）</option>
              <option value="editor">编辑（审稿管理）</option>
              <option value="super_admin">超级管理员</option>
            </select>

            <button
              :disabled="u.id === currentUser?.id"
              class="rounded-lg border px-3 py-1.5 transition disabled:opacity-40"
              :class="u.is_active ? 'border-rose-200 text-rose-600 hover:bg-rose-50' : 'border-emerald-200 text-emerald-700 hover:bg-emerald-50'"
              @click="toggleActive(u)"
            >
              {{ u.is_active ? '停用' : '启用' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { AdminUser, UserRole } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { user: currentUser, roleMeta } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const users = ref<AdminUser[]>([])
const q = ref('')
const roleFilter = ref('')

async function loadUsers() {
  try {
    const query: Record<string, any> = {}
    if (q.value.trim()) query.q = q.value.trim()
    if (roleFilter.value) query.role = roleFilter.value
    users.value = await request<AdminUser[]>('/admin/users', { query })
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

onMounted(loadUsers)

async function changeRole(u: AdminUser, role: UserRole) {
  try {
    const updated = await request<AdminUser>(`/admin/users/${u.id}/role`, {
      method: 'PATCH',
      body: { role },
    })
    u.role = updated.role
    toast.success(`已将 ${u.nickname} 设为「${roleMeta(role)?.label}」`)
  } catch (err) {
    toast.error(extractErrorMessage(err))
    await loadUsers()
  }
}

async function toggleActive(u: AdminUser) {
  try {
    await request(`/admin/users/${u.id}/status`, {
      method: 'PATCH',
      body: { is_active: !u.is_active },
    })
    u.is_active = !u.is_active
    toast.success(u.is_active ? '账号已重新启用' : '账号已停用')
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}
</script>
