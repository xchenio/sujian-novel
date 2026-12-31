<template>
  <div class="flex min-h-dvh flex-col bg-paper-100 text-ink-900">
    <!-- Minimalist Sticky Header -->
    <header class="sticky top-0 z-40 border-b border-paper-300/80 bg-paper-100/90 backdrop-blur-md pt-safe">
      <div class="mx-auto flex h-14 max-w-4xl items-center justify-between gap-3 px-4">
        <div class="flex items-center gap-3">
          <NuxtLink to="/" class="flex items-center gap-2 font-serif text-lg font-semibold tracking-wide text-ink-900 transition hover:opacity-80">
            <SiteLogo size="md" />
            <span>{{ siteInfo.site_name || '素笺' }}</span>
          </NuxtLink>
        </div>

        <div class="flex items-center gap-2">
          <!-- Compact Search Toggle -->
          <button
            class="inline-flex h-9 w-9 items-center justify-center rounded-lg text-ink-500 transition hover:bg-paper-200 hover:text-ink-900"
            aria-label="搜索"
            @click="showSearch = !showSearch"
          >
            <Search class="h-4 w-4" />
          </button>

          <template v-if="isLoggedIn && user">
            <NuxtLink
              :to="isSuperAdmin ? '/admin' : '/studio'"
              class="inline-flex items-center gap-1.5 rounded-lg bg-ink-900 px-3 py-1.5 text-xs font-medium text-paper-50 transition hover:bg-ink-700 sm:text-sm"
            >
              <PenLine class="h-3.5 w-3.5" />
              <span>{{ isSuperAdmin ? '后台' : isEditor ? '工作台' : '投稿' }}</span>
            </NuxtLink>

            <div class="relative">
              <button
                class="flex h-9 items-center gap-1.5 rounded-lg border border-paper-300 bg-white px-2.5 text-xs font-medium text-ink-700 transition hover:border-ink-400"
                @click="menuOpen = !menuOpen"
              >
                <SmartImg
                  v-if="user.avatar_url"
                  :src="user.avatar_url"
                  :alt="user.nickname"
                  class="h-5 w-5 rounded-full object-cover"
                />
                <span class="max-w-[72px] truncate">{{ user.nickname }}</span>
                <ChevronDown class="h-3.5 w-3.5 text-ink-400" />
              </button>

              <div
                v-if="menuOpen"
                class="fixed inset-0 z-40"
                @click="menuOpen = false"
              />
              <div
                v-if="menuOpen"
                class="absolute right-0 z-50 mt-2 w-48 overflow-hidden rounded-xl border border-paper-300 bg-white py-1.5 shadow-xl"
              >
                <div class="border-b border-paper-200 px-3.5 py-2">
                  <div class="truncate text-sm font-medium text-ink-900">{{ user.nickname }}</div>
                  <div class="mt-0.5 text-xs text-ink-500">{{ roleMeta(user.role)?.label }}</div>
                </div>
                <NuxtLink to="/studio/profile" class="flex items-center gap-2 px-3.5 py-2 text-sm text-ink-700 hover:bg-paper-100" @click="menuOpen = false">
                  <UserCircle2 class="h-4 w-4 text-ink-400" /> 个人中心
                </NuxtLink>
                <NuxtLink to="/studio" class="flex items-center gap-2 px-3.5 py-2 text-sm text-ink-700 hover:bg-paper-100" @click="menuOpen = false">
                  <PenLine class="h-4 w-4 text-ink-400" /> 创作工作台
                </NuxtLink>
                <NuxtLink to="/studio/bookmarks" class="flex items-center gap-2 px-3.5 py-2 text-sm text-ink-700 hover:bg-paper-100" @click="menuOpen = false">
                  <Bookmark class="h-4 w-4 text-ink-400" /> 我的书架
                </NuxtLink>
                <NuxtLink v-if="isEditor" to="/admin/reviews" class="flex items-center justify-between gap-2 px-3.5 py-2 text-sm text-emerald-700 hover:bg-emerald-50" @click="menuOpen = false">
                  <span class="flex items-center gap-2">
                    <CheckCircle2 class="h-4 w-4" /> 审稿中心
                  </span>
                  <span
                    v-if="pendingCount > 0"
                    class="inline-flex min-w-[18px] items-center justify-center rounded-full bg-accent-600 px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white"
                  >
                    {{ pendingCount > 99 ? '99+' : pendingCount }}
                  </span>
                </NuxtLink>
                <NuxtLink v-if="isSuperAdmin" to="/admin" class="flex items-center gap-2 px-3.5 py-2 text-sm text-accent-600 hover:bg-accent-50" @click="menuOpen = false">
                  <Shield class="h-4 w-4" /> 超级管理员后台
                </NuxtLink>
                <div class="my-1 border-t border-paper-200" />
                <button class="flex w-full items-center gap-2 px-3.5 py-2 text-left text-sm text-rose-600 hover:bg-rose-50" @click="handleLogout">
                  <LogOut class="h-4 w-4" /> 退出登录
                </button>
              </div>
            </div>
          </template>

          <template v-else>
            <NuxtLink
              to="/auth/login"
              class="rounded-lg px-3 py-1.5 text-sm text-ink-700 transition hover:bg-paper-200"
            >
              登录
            </NuxtLink>
            <NuxtLink
              to="/auth/register"
              class="rounded-lg bg-ink-900 px-3 py-1.5 text-sm font-medium text-paper-50 transition hover:bg-ink-700"
            >
              注册
            </NuxtLink>
          </template>
        </div>
      </div>

      <!-- Expandable Search Bar -->
      <div v-if="showSearch" class="border-t border-paper-200 bg-paper-50 px-4 py-2.5">
        <form class="mx-auto flex max-w-4xl items-center gap-2" @submit.prevent="submitSearch">
          <input
            v-model="searchQuery"
            type="search"
            placeholder="搜索单篇、作品集标题或简介..."
            class="w-full rounded-lg border border-paper-300 bg-white px-3.5 py-2 text-sm text-ink-900 placeholder:text-ink-400 focus:border-ink-900 focus:outline-none"
            autofocus
          />
          <button
            type="submit"
            class="shrink-0 rounded-lg bg-ink-900 px-4 py-2 text-sm font-medium text-paper-50 hover:bg-ink-700"
          >
            搜索
          </button>
        </form>
      </div>
    </header>

    <main class="mx-auto w-full max-w-4xl flex-1 px-4 py-6 sm:py-8">
      <slot />
    </main>

    <footer class="border-t border-paper-300/60 bg-paper-50 py-6 text-center text-xs text-ink-400 pb-safe">
      <div class="mx-auto max-w-4xl space-y-2 px-4">
        <p class="font-serif tracking-wide text-ink-500">
          {{ siteInfo.footer_text || `${siteInfo.site_name} · ${siteInfo.tagline}` }}
        </p>
        <div
          v-if="siteInfo.icp_number || siteInfo.public_security_number"
          class="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[11px] text-ink-400"
        >
          <a
            v-if="siteInfo.icp_number"
            href="https://beian.miit.gov.cn/"
            target="_blank"
            rel="noopener noreferrer"
            class="transition hover:text-ink-700 hover:underline"
          >
            {{ siteInfo.icp_number }}
          </a>
          <a
            v-if="siteInfo.public_security_number"
            :href="publicSecurityUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1 transition hover:text-ink-700 hover:underline"
          >
            <Shield class="h-3 w-3 opacity-70" />
            <span>{{ siteInfo.public_security_number }}</span>
          </a>
        </div>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { Bookmark, CheckCircle2, ChevronDown, LogOut, PenLine, Search, Shield, UserCircle2 } from 'lucide-vue-next'

const { user, isLoggedIn, isEditor, isSuperAdmin, logout, roleMeta } = useAuth()
const { siteInfo, singleLabel, collectionLabel } = useSiteConfig()
const { pendingCount, refreshPendingCount } = usePendingReviewCount()
const toast = useToast()

onMounted(() => {
  if (isEditor.value) refreshPendingCount()
})

const publicSecurityUrl = computed(() => {
  const digits = (siteInfo.value.public_security_number || '').replace(/\D+/g, '')
  return digits
    ? `https://beian.mps.gov.cn/#/query/webSearch?code=${digits}`
    : 'https://beian.mps.gov.cn/'
})
const route = useRoute()
const router = useRouter()

const menuOpen = ref(false)
const showSearch = ref(false)
const searchQuery = ref('')

function submitSearch() {
  const q = searchQuery.value.trim()
  showSearch.value = false
  router.push({ path: '/singles', query: q ? { q, all: '1' } : {} })
}

async function handleLogout() {
  menuOpen.value = false
  await logout()
  toast.success('已退出登录')
  router.push('/')
}
</script>
