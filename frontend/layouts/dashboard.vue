<template>
  <div class="min-h-dvh bg-paper-100 text-ink-900 lg:flex">
    <!-- Mobile Top Header -->
    <header class="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-paper-300 bg-white/95 px-4 backdrop-blur lg:hidden pt-safe">
      <div class="flex items-center gap-2.5">
        <button
          class="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-paper-300 text-ink-700"
          aria-label="菜单"
          @click="mobileNavOpen = true"
        >
          <Menu class="h-4 w-4" />
          <span
            v-if="isEditor && pendingCount > 0"
            class="absolute -right-1 -top-1 inline-flex h-4 min-w-[16px] items-center justify-center rounded-full bg-accent-600 px-1 text-[10px] font-semibold text-white"
          >
            {{ pendingCount > 99 ? '99+' : pendingCount }}
          </span>
        </button>
        <span class="font-serif text-base font-semibold">创作与管理中心</span>
      </div>
      <NuxtLink to="/" class="text-xs font-medium text-ink-500 hover:text-ink-900">返回前台</NuxtLink>
    </header>

    <!-- Mobile Slide-Over Drawer -->
    <div v-if="mobileNavOpen" class="fixed inset-0 z-50 lg:hidden">
      <div class="absolute inset-0 bg-black/35 backdrop-blur-xs" @click="mobileNavOpen = false" />
      <aside class="relative flex h-full w-72 max-w-[82vw] flex-col bg-white shadow-2xl">
        <div class="flex h-14 items-center justify-between border-b border-paper-200 px-4">
          <NuxtLink to="/" class="font-serif text-base font-semibold" @click="mobileNavOpen = false">素笺 · 工作台</NuxtLink>
          <button class="rounded-lg p-1.5 text-ink-500 hover:bg-paper-100" @click="mobileNavOpen = false">
            <X class="h-4 w-4" />
          </button>
        </div>
        <div class="flex-1 overflow-y-auto p-3" @click="mobileNavOpen = false">
          <nav class="space-y-5">
            <div v-for="group in navGroups" :key="group.title">
              <div class="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-ink-400">
                {{ group.title }}
              </div>
              <div class="space-y-0.5">
                <NuxtLink
                  v-for="item in group.items"
                  :key="item.to"
                  :to="item.to"
                  class="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm transition"
                  :class="
                    isNavActive(item.to)
                      ? 'bg-paper-200 font-medium text-ink-900'
                      : 'text-ink-500 hover:bg-paper-100 hover:text-ink-900'
                  "
                >
                  <component
                    :is="item.icon"
                    class="h-4 w-4"
                    :class="isNavActive(item.to) ? 'text-ink-900' : 'text-ink-400'"
                  />
                  <span class="flex-1">{{ item.label }}</span>
                  <span
                    v-if="item.badge && item.badge > 0"
                    class="inline-flex min-w-[20px] items-center justify-center rounded-full bg-accent-600 px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white tabular-nums"
                  >
                    {{ item.badge > 99 ? '99+' : item.badge }}
                  </span>
                </NuxtLink>
              </div>
            </div>
          </nav>
        </div>
      </aside>
    </div>

    <!-- Desktop Sidebar -->
    <aside class="hidden w-60 shrink-0 flex-col border-r border-paper-300/80 bg-white lg:flex">
      <div class="flex h-14 items-center justify-between border-b border-paper-200 px-5">
        <NuxtLink to="/" class="flex items-center gap-2 font-serif text-base font-semibold text-ink-900">
          <SiteLogo size="sm" />
          <span class="truncate">{{ siteInfo.site_name || '素笺文学' }}</span>
        </NuxtLink>
        <NuxtLink to="/" class="shrink-0 text-xs text-ink-400 hover:text-ink-900">前台</NuxtLink>
      </div>

      <div v-if="user" class="flex items-center gap-3 border-b border-paper-200 px-5 py-3.5">
        <NuxtLink to="/studio/profile" class="h-10 w-10 shrink-0 overflow-hidden rounded-full border border-paper-300 bg-paper-200">
          <SmartImg
            v-if="user.avatar_url"
            :src="user.avatar_url"
            :alt="user.nickname"
            class="h-full w-full object-cover"
          />
          <div v-else class="flex h-full w-full items-center justify-center font-serif text-sm font-semibold text-ink-700">
            {{ (user.nickname || '笺').slice(0, 1) }}
          </div>
        </NuxtLink>
        <div class="min-w-0">
          <div class="truncate text-sm font-medium text-ink-900">{{ user.nickname }}</div>
          <div class="mt-0.5 inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium" :class="roleMeta(user.role)?.color">
            {{ roleMeta(user.role)?.label }}
          </div>
        </div>
      </div>

      <div class="flex-1 overflow-y-auto p-3">
        <nav class="space-y-5">
          <div v-for="group in navGroups" :key="group.title">
            <div class="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-ink-400">
              {{ group.title }}
            </div>
            <div class="space-y-0.5">
              <NuxtLink
                v-for="item in group.items"
                :key="item.to"
                :to="item.to"
                class="relative flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm transition"
                :class="
                  isNavActive(item.to)
                    ? 'bg-paper-200 font-medium text-ink-900'
                    : 'text-ink-500 hover:bg-paper-100 hover:text-ink-900'
                "
              >
                <span
                  v-if="isNavActive(item.to)"
                  class="absolute left-0 top-1/2 h-4 w-0.5 -translate-y-1/2 rounded-full bg-ink-900"
                />
                <component
                  :is="item.icon"
                  class="h-4 w-4"
                  :class="isNavActive(item.to) ? 'text-ink-900' : 'text-ink-400'"
                />
                <span class="flex-1">{{ item.label }}</span>
                <span
                  v-if="item.badge && item.badge > 0"
                  class="inline-flex min-w-[20px] items-center justify-center rounded-full bg-accent-600 px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white tabular-nums"
                >
                  {{ item.badge > 99 ? '99+' : item.badge }}
                </span>
              </NuxtLink>
            </div>
          </div>
        </nav>
      </div>

      <div class="border-t border-paper-200 p-3">
        <button
          class="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-ink-500 transition hover:bg-rose-50 hover:text-rose-600"
          @click="handleLogout"
        >
          <LogOut class="h-4 w-4" />
          <span>退出登录</span>
        </button>
      </div>
    </aside>

    <!-- Main Workspace -->
    <main class="min-w-0 flex-1 px-4 py-5 sm:px-6 lg:px-8 lg:py-7">
      <div class="mx-auto max-w-5xl">
        <slot />
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import {
  Award,
  BellRing,
  Bookmark,
  BookOpen,
  CheckCircle2,
  Cloud,
  FilePlus2,
  FolderPlus,
  HardDriveDownload,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Tags,
  UserCircle2,
  Users,
  X,
} from 'lucide-vue-next'

const { user, isEditor, isSuperAdmin, logout, roleMeta } = useAuth()
const { siteInfo, singleLabel, collectionLabel } = useSiteConfig()
const { pendingCount, refreshPendingCount } = usePendingReviewCount()
const { request } = useApi()
const toast = useToast()
const route = useRoute()
const router = useRouter()
const mobileNavOpen = ref(false)
const pendingFeaturedCount = ref(0)

async function refreshFeaturedAppCount() {
  if (!isSuperAdmin.value) return
  try {
    const res = await request<{ pending_count: number }>('/admin/featured-applications/count', {}, false)
    pendingFeaturedCount.value = Number(res.pending_count || 0)
  } catch {
    // ignore
  }
}

onMounted(() => {
  if (isEditor.value) refreshPendingCount()
  if (isSuperAdmin.value) refreshFeaturedAppCount()
})

watch(
  () => route.fullPath,
  () => {
    if (isEditor.value) refreshPendingCount()
    if (isSuperAdmin.value) refreshFeaturedAppCount()
  },
)

function isNavActive(target: string): boolean {
  const [targetPath, targetQueryStr] = target.split('?')
  if (route.path !== targetPath) return false
  if (!targetQueryStr) {
    return true
  }
  const params = new URLSearchParams(targetQueryStr)
  for (const [k, v] of params.entries()) {
    const cur = String(route.query[k] || (k === 'type' ? 'single' : ''))
    if (cur !== v) return false
  }
  return true
}

const navGroups = computed(() => {
  const groups: Array<{
    title: string
    items: Array<{ label: string; to: string; icon: any; badge?: number }>
  }> = []

  if (isSuperAdmin.value) {
    groups.push({
      title: '站点总览',
      items: [{ label: '站点概览', to: '/admin', icon: LayoutDashboard }],
    })
  }

  const studioItems: Array<{ label: string; to: string; icon: any; badge?: number }> = [
    { label: '我的作品与草稿', to: '/studio', icon: BookOpen },
    { label: `投稿${singleLabel.value}`, to: '/studio/new?type=single', icon: FilePlus2 },
    { label: `新建${collectionLabel.value}`, to: '/studio/new?type=collection', icon: FolderPlus },
    { label: '审稿反馈', to: '/studio/reviews', icon: MessageSquareText },
    { label: '我的书架', to: '/studio/bookmarks', icon: Bookmark },
    { label: '个人中心', to: '/studio/profile', icon: UserCircle2 },
  ]
  if (user.value?.role === 'author') {
    studioItems.push({ label: '申请特约作者', to: '/studio/featured-apply', icon: Award })
  }
  groups.push({
    title: '创作工作台',
    items: studioItems,
  })

  if (isEditor.value) {
    groups.push({
      title: '编务与审核',
      items: [
        {
          label: '待审稿件队列',
          to: '/admin/reviews',
          icon: CheckCircle2,
          badge: pendingCount.value,
        },
      ],
    })
  }

  if (isSuperAdmin.value) {
    groups.push({
      title: '超级管理员',
      items: [
        { label: '用户与身份', to: '/admin/users', icon: Users, badge: pendingFeaturedCount.value },
        { label: '分类与标签', to: '/admin/taxonomy', icon: Tags },
        { label: '基础与备案', to: '/admin/settings', icon: Settings },
        { label: '展示与功能', to: '/admin/appearance', icon: SlidersHorizontal },
        { label: '邮件与通知', to: '/admin/notifications', icon: BellRing },
        { label: '存储与图床', to: '/admin/storage', icon: Cloud },
        { label: '安全与防刷', to: '/admin/security', icon: ShieldCheck },
        { label: '数据备份', to: '/admin/backups', icon: HardDriveDownload },
        { label: '审计日志', to: '/admin/logs', icon: History },
      ],
    })
  }

  return groups
})

async function handleLogout() {
  await logout()
  toast.success('已退出登录')
  router.push('/')
}
</script>
