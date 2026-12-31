<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-serif text-2xl font-semibold text-ink-900">用户与身份管理</h1>
        <p class="mt-1 text-xs text-ink-500">管理全站用户身份、审批普通作者提交的「特约作者」资格申请及账号启用状态</p>
      </div>

      <!-- Top Tab Switcher -->
      <div class="inline-flex rounded-xl border border-paper-300 bg-white p-1 text-xs">
        <button
          type="button"
          class="rounded-lg px-3.5 py-1.5 font-medium transition"
          :class="activeTab === 'users' ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:text-ink-900'"
          @click="switchTab('users')"
        >
          用户列表
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 font-medium transition"
          :class="activeTab === 'applications' ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:text-ink-900'"
          @click="switchTab('applications')"
        >
          <span>特约作者申请</span>
          <span
            v-if="pendingAppCount > 0"
            class="inline-flex min-w-[18px] items-center justify-center rounded-full px-1.5 py-0.5 text-[10px] font-semibold leading-none"
            :class="activeTab === 'applications' ? 'bg-amber-400 text-ink-900' : 'bg-accent-600 text-white'"
          >
            {{ pendingAppCount > 99 ? '99+' : pendingAppCount }}
          </span>
        </button>
      </div>
    </div>

    <!-- Tab 1: Users Management -->
    <template v-if="activeTab === 'users'">
      <div class="flex flex-wrap items-center gap-2.5 rounded-2xl border border-paper-300/80 bg-white p-4">
        <input
          v-model="q"
          type="search"
          placeholder="搜索昵称或邮箱..."
          class="min-w-[200px] flex-1 rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
          @keyup.enter="onSearchUsers"
        />
        <select
          v-model="roleFilter"
          class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:outline-none"
          @change="onSearchUsers"
        >
          <option value="">全部身份</option>
          <option value="author">作者</option>
          <option value="featured_author">特约作者</option>
          <option value="editor">编辑</option>
          <option value="super_admin">超级管理员</option>
        </select>
        <button class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50" @click="onSearchUsers">
          查询
        </button>
        <span class="ml-auto text-xs text-ink-400">共 {{ usersTotal }} 位</span>
      </div>

      <div class="overflow-hidden rounded-2xl border border-paper-300/80 bg-white">
        <div v-if="usersLoading" class="py-12 text-center text-sm text-ink-400">
          加载用户列表中...
        </div>
        <div v-else-if="users.length" class="divide-y divide-paper-200">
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
        <div v-else class="py-12 text-center text-sm text-ink-400">
          暂无符合条件的用户
        </div>

        <div v-if="usersTotal > usersPageSize" class="border-t border-paper-200 px-4 py-4">
          <NumberPagination
            :page="usersPage"
            :page-size="usersPageSize"
            :total="usersTotal"
            @update:page="onUsersPageChange"
          />
        </div>
      </div>
    </template>

    <!-- Tab 2: Featured Author Applications Review -->
    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
          <button
            v-for="st in appFilters"
            :key="st.value"
            type="button"
            class="rounded-full border px-3 py-1 transition"
            :class="
              appStatusFilter === st.value
                ? 'border-ink-900 bg-ink-900 text-paper-50'
                : 'border-paper-300 bg-white text-ink-600 hover:border-ink-500'
            "
            @click="appStatusFilter = st.value; appPage = 1; loadApplications()"
          >
            {{ st.label }}
          </button>
        </div>
        <button
          type="button"
          class="rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs text-ink-700 hover:border-ink-900"
          @click="loadApplications"
        >
          刷新申请
        </button>
      </div>

      <div v-if="appsLoading" class="rounded-2xl border border-paper-300/80 bg-white py-12 text-center text-sm text-ink-400">
        加载申请列表中...
      </div>

      <div v-else-if="applications.length" class="space-y-4">
        <div
          v-for="app in applications"
          :key="app.id"
          class="space-y-3 rounded-2xl border border-paper-300/80 bg-white p-5"
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div class="flex flex-wrap items-center gap-2">
                <NuxtLink
                  :to="`/author/${app.applicant.id}`"
                  class="font-serif text-base font-semibold text-ink-900 hover:underline"
                >
                  {{ app.applicant.nickname }}
                </NuxtLink>
                <span class="rounded-full border px-2 py-0.5 text-[11px]" :class="roleMeta(app.applicant.role)?.color">
                  {{ roleMeta(app.applicant.role)?.label }}
                </span>
                <span
                  class="rounded-full border px-2 py-0.5 text-[11px] font-medium"
                  :class="appStatusBadge(app.status).cls"
                >
                  {{ appStatusBadge(app.status).label }}
                </span>
              </div>
              <div class="mt-1 text-xs text-ink-400">
                {{ app.applicant.email }} · 已发 {{ app.applicant.published_works }} 部作品（{{ formatWords(app.applicant.published_words) }}）· 申请于 {{ formatDate(app.created_at) }}
              </div>
            </div>
          </div>

          <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3.5 text-sm leading-relaxed text-ink-800 whitespace-pre-wrap">
            {{ app.reason }}
          </div>

          <div v-if="app.sample_works?.length" class="flex flex-wrap items-center gap-1.5 text-xs">
            <span class="text-ink-400">附带代表作：</span>
            <NuxtLink
              v-for="sw in app.sample_works"
              :key="sw.id"
              :to="sw.work_type === 'collection' ? `/collections/${sw.id}` : `/singles/${sw.id}`"
              target="_blank"
              class="rounded-full border border-paper-300 bg-white px-2.5 py-0.5 text-[11px] text-ink-700 hover:border-ink-900"
            >
              《{{ sw.title }}》({{ formatWords(sw.word_count) }})
            </NuxtLink>
          </div>

          <!-- Pending Approval Controls -->
          <div v-if="app.status === 'pending'" class="space-y-2.5 border-t border-paper-200 pt-3">
            <input
              v-model="reviewNotes[app.id]"
              type="text"
              maxlength="1000"
              placeholder="审批寄语或拒绝理由（通过时选填，拒绝时必填）"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <div class="flex flex-wrap justify-end gap-2">
              <button
                type="button"
                :disabled="reviewingId === app.id"
                class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-1.5 text-xs font-medium text-rose-700 transition hover:bg-rose-100 disabled:opacity-50"
                @click="reviewApplication(app.id, 'reject')"
              >
                拒绝申请
              </button>
              <button
                type="button"
                :disabled="reviewingId === app.id"
                class="rounded-xl bg-emerald-700 px-4 py-1.5 text-xs font-medium text-white transition hover:bg-emerald-800 disabled:opacity-50"
                @click="reviewApplication(app.id, 'approve')"
              >
                {{ reviewingId === app.id ? '处理中...' : '通过并升级为特约作者' }}
              </button>
            </div>
          </div>

          <!-- Already Reviewed Metadata -->
          <div v-else class="border-t border-paper-200 pt-2.5 text-xs text-ink-500">
            <span>审批人：{{ app.reviewer?.nickname || '超级管理员' }}</span>
            <span v-if="app.reviewed_at"> · {{ formatDate(app.reviewed_at) }}</span>
            <span v-if="app.review_note"> · 备注：{{ app.review_note }}</span>
          </div>
        </div>

        <div v-if="appsTotal > appsPageSize" class="pt-2">
          <NumberPagination
            :page="appPage"
            :page-size="appsPageSize"
            :total="appsTotal"
            @update:page="onAppsPageChange"
          />
        </div>
      </div>

      <div v-else class="rounded-2xl border border-paper-300/80 bg-white py-12 text-center text-sm text-ink-400">
        当前筛选条件下暂无特约作者申请
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import type { AdminUser, UserBrief, UserRole } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

interface FeaturedAppItem {
  id: number
  status: 'pending' | 'approved' | 'rejected'
  reason: string
  review_note: string | null
  created_at: string
  reviewed_at: string | null
  applicant: UserBrief & {
    email: string
    created_at: string
    published_works: number
    published_words: number
  }
  reviewer: UserBrief | null
  sample_works: Array<{ id: number; title: string; work_type: string; word_count: number }>
}

const route = useRoute()
const router = useRouter()
const { user: currentUser, roleMeta } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const activeTab = ref<'users' | 'applications'>(
  route.query.tab === 'applications' ? 'applications' : 'users',
)
const users = ref<AdminUser[]>([])
const usersLoading = ref(false)
const usersPage = ref(1)
const usersPageSize = 10
const usersTotal = ref(0)
const q = ref('')
const roleFilter = ref('')

const applications = ref<FeaturedAppItem[]>([])
const appsLoading = ref(false)
const appPage = ref(1)
const appsPageSize = 10
const appsTotal = ref(0)
const appStatusFilter = ref<'pending' | 'all' | 'approved' | 'rejected'>('pending')
const pendingAppCount = ref(0)
const reviewingId = ref<number | null>(null)
const reviewNotes = reactive<Record<number, string>>({})

const appFilters: Array<{ value: 'pending' | 'all' | 'approved' | 'rejected'; label: string }> = [
  { value: 'pending', label: '待审批' },
  { value: 'all', label: '全部记录' },
  { value: 'approved', label: '已通过' },
  { value: 'rejected', label: '已拒绝' },
]

function appStatusBadge(st: string) {
  if (st === 'approved') return { label: '已通过', cls: 'border-emerald-200 bg-emerald-50 text-emerald-700' }
  if (st === 'rejected') return { label: '已拒绝', cls: 'border-rose-200 bg-rose-50 text-rose-700' }
  return { label: '待审批', cls: 'border-amber-200 bg-amber-50 text-amber-800' }
}

function switchTab(tab: 'users' | 'applications') {
  activeTab.value = tab
  router.replace({ query: tab === 'applications' ? { tab: 'applications' } : {} })
  if (tab === 'applications') loadApplications()
  else loadUsers()
}

async function loadPendingCount() {
  try {
    const res = await request<{ pending_count: number }>('/admin/featured-applications/count')
    pendingAppCount.value = Number(res.pending_count || 0)
  } catch {
    pendingAppCount.value = 0
  }
}

async function loadUsers() {
  usersLoading.value = true
  try {
    const query: Record<string, any> = {
      page: usersPage.value,
      page_size: usersPageSize,
    }
    if (q.value.trim()) query.q = q.value.trim()
    if (roleFilter.value) query.role = roleFilter.value
    const res = await request<{ items: AdminUser[]; total: number; page: number; page_size: number } | AdminUser[]>(
      '/admin/users',
      { query },
    )
    if (Array.isArray(res)) {
      users.value = res
      usersTotal.value = res.length
    } else {
      users.value = res.items || []
      usersTotal.value = Number(res.total || 0)
    }
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    usersLoading.value = false
  }
}

function onSearchUsers() {
  usersPage.value = 1
  loadUsers()
}

function onUsersPageChange(nextPage: number) {
  usersPage.value = nextPage
  loadUsers()
}

async function loadApplications() {
  appsLoading.value = true
  try {
    const res = await request<{ items: FeaturedAppItem[]; total: number; page: number; page_size: number } | FeaturedAppItem[]>(
      '/admin/featured-applications',
      {
        query: {
          status: appStatusFilter.value,
          page: appPage.value,
          page_size: appsPageSize,
        },
      },
    )
    if (Array.isArray(res)) {
      applications.value = res
      appsTotal.value = res.length
    } else {
      applications.value = res.items || []
      appsTotal.value = Number(res.total || 0)
    }
    await loadPendingCount()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    appsLoading.value = false
  }
}

function onAppsPageChange(nextPage: number) {
  appPage.value = nextPage
  loadApplications()
}

async function reviewApplication(appId: number, action: 'approve' | 'reject') {
  const note = (reviewNotes[appId] || '').trim()
  if (action === 'reject' && !note) {
    toast.error('拒绝申请请先填写说明，方便作者了解原因')
    return
  }
  reviewingId.value = appId
  try {
    const res = await request<{ message: string }>(`/admin/featured-applications/${appId}/review`, {
      method: 'POST',
      body: { action, note: note || null },
    })
    toast.success(res.message)
    reviewNotes[appId] = ''
    await Promise.all([loadApplications(), loadUsers()])
  } catch (err) {
    toast.error(extractErrorMessage(err, '审批处理失败'))
  } finally {
    reviewingId.value = null
  }
}

onMounted(async () => {
  await loadPendingCount()
  if (activeTab.value === 'applications') await loadApplications()
  else await loadUsers()
})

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
