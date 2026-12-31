<template>
  <div class="space-y-6">
    <!-- Top Editorial Command Header -->
    <header class="flex flex-col justify-between gap-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:flex-row sm:items-center sm:px-6">
      <div>
        <div class="flex flex-wrap items-center gap-2.5">
          <h1 class="font-serif text-2xl font-semibold text-ink-900">站点概览</h1>
          <span
            v-if="overview"
            class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium"
            :class="
              overview.health.status === 'healthy'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                : 'border-amber-200 bg-amber-50 text-amber-800'
            "
          >
            <span
              class="h-1.5 w-1.5 rounded-full"
              :class="overview.health.status === 'healthy' ? 'bg-emerald-500' : 'bg-amber-500'"
            />
            {{ overview.health.status === 'healthy' ? '服务运行正常' : '响应偏慢' }}
            <span class="font-mono opacity-80">· DB {{ overview.health.db_latency_ms }}ms</span>
          </span>
        </div>
        <p class="mt-1.5 text-xs text-ink-500">
          <template v-if="overview">
            {{ overview.health.db_engine }} · 已连续运行 {{ formatUptime(overview.health.uptime_seconds) }} · 近 7 日上新 {{ overview.stats.weekly_published }} 篇
          </template>
          <template v-else>
            正在拉取全站运营数据、SEO 体检与安全态势...
          </template>
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2 text-xs">
        <button
          type="button"
          :disabled="loading"
          class="inline-flex items-center gap-1.5 rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 font-medium text-ink-700 transition hover:border-ink-900 hover:bg-white disabled:opacity-50"
          @click="loadAll"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
          <span>刷新体检</span>
        </button>
        <NuxtLink
          to="/admin/settings"
          class="inline-flex items-center gap-1.5 rounded-xl bg-ink-900 px-3.5 py-2 font-medium text-paper-50 transition hover:bg-ink-700"
        >
          <Settings class="h-3.5 w-3.5" />
          <span>SEO 与站点设置</span>
        </NuxtLink>
      </div>
    </header>

    <!-- Row 1: 4-Column Core KPI Bento Cards -->
    <section v-if="overview" class="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
      <!-- Works & Words -->
      <div class="rounded-2xl border border-paper-300/80 bg-white p-5 transition hover:border-paper-300 hover:shadow-2xs">
        <div class="flex items-center justify-between">
          <span class="text-xs font-medium text-ink-500">已发布作品</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-paper-100 text-ink-700">
            <BookOpen class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2.5 flex items-baseline gap-2">
          <span class="font-serif text-3xl font-semibold tabular-nums text-ink-900">
            {{ overview.stats.singles_published + overview.stats.collections_published }}
          </span>
          <span class="text-xs text-ink-400">部 · {{ formatWords(overview.stats.total_words) }}</span>
        </div>
        <div class="mt-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-ink-400">
          <span>{{ singleLabel }} {{ overview.stats.singles_published }}</span>
          <span>·</span>
          <span>{{ collectionLabel }} {{ overview.stats.collections_published }} ({{ overview.stats.chapters_published }} 章)</span>
          <span v-if="overview.stats.drafts_total > 0">· 草稿 {{ overview.stats.drafts_total }}</span>
        </div>
      </div>

      <!-- Pending Review Queue -->
      <NuxtLink
        to="/admin/reviews"
        class="group rounded-2xl border p-5 transition"
        :class="
          overview.stats.pending_reviews > 0
            ? 'border-amber-300/90 bg-amber-50/70 hover:border-amber-400 hover:bg-amber-50'
            : 'border-paper-300/80 bg-white hover:border-ink-400'
        "
      >
        <div class="flex items-center justify-between">
          <span
            class="text-xs font-medium"
            :class="overview.stats.pending_reviews > 0 ? 'text-amber-900' : 'text-ink-500'"
          >
            待审稿件队列
          </span>
          <span
            class="flex h-8 w-8 items-center justify-center rounded-xl"
            :class="
              overview.stats.pending_reviews > 0
                ? 'bg-amber-200/70 text-amber-900'
                : 'bg-emerald-50 text-emerald-700'
            "
          >
            <CheckCircle2 class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2.5 flex items-baseline gap-2">
          <span
            class="font-serif text-3xl font-semibold tabular-nums"
            :class="overview.stats.pending_reviews > 0 ? 'text-amber-900' : 'text-ink-900'"
          >
            {{ overview.stats.pending_reviews }}
          </span>
          <span
            class="text-xs"
            :class="overview.stats.pending_reviews > 0 ? 'text-amber-800' : 'text-emerald-700'"
          >
            {{ overview.stats.pending_reviews > 0 ? '篇待审阅' : '已全部清空' }}
          </span>
        </div>
        <div
          class="mt-2.5 text-[11px] font-medium"
          :class="overview.stats.pending_reviews > 0 ? 'text-amber-800 group-hover:underline' : 'text-ink-400'"
        >
          {{ overview.stats.pending_reviews > 0 ? '前往编辑审稿中心处理 →' : '审稿队列运行顺畅 · 点击查看 →' }}
        </div>
      </NuxtLink>

      <!-- Registered Users & Roles -->
      <NuxtLink
        to="/admin/users"
        class="group rounded-2xl border border-paper-300/80 bg-white p-5 transition hover:border-ink-400"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-medium text-ink-500">社区成员</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-amber-50 text-amber-800">
            <Users class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2.5 flex items-baseline gap-2">
          <span class="font-serif text-3xl font-semibold tabular-nums text-ink-900">
            {{ overview.stats.users_total }}
          </span>
          <span class="text-xs text-ink-400">位注册用户</span>
        </div>
        <div class="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ink-400">
          <span>特约 {{ overview.stats.role_counts.featured_author }}</span>
          <span>·</span>
          <span>编辑 {{ overview.stats.role_counts.editor }}</span>
          <span>·</span>
          <span>作者 {{ overview.stats.role_counts.author }}</span>
        </div>
      </NuxtLink>

      <!-- Engagement & Traffic -->
      <div class="rounded-2xl border border-paper-300/80 bg-white p-5 transition hover:border-paper-300 hover:shadow-2xs">
        <div class="flex items-center justify-between">
          <span class="text-xs font-medium text-ink-500">阅读与互动</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-rose-50 text-rose-700">
            <Heart class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2.5 flex items-baseline gap-2">
          <span class="font-serif text-3xl font-semibold tabular-nums text-ink-900">
            {{ formatCount(overview.stats.views_total) }}
          </span>
          <span class="text-xs text-ink-400">次累计浏览</span>
        </div>
        <div class="mt-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-ink-400">
          <span>点赞 {{ formatCount(overview.stats.likes_total) }}</span>
          <span>·</span>
          <span>评论 {{ overview.stats.comments_total }} 条</span>
        </div>
      </div>
    </section>

    <!-- Row 2: Two-Column Diagnostics — (SEO + Cloud Storage) & (System Health + Security Posture) -->
    <section v-if="overview" class="grid gap-5 lg:grid-cols-2">
      <!-- Left Column: Site-Level SEO + Dedicated Cloud Storage Card -->
      <div class="flex flex-col gap-5">
        <!-- Card A: Site-Level SEO Readiness -->
        <div class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2.5">
              <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                <Globe class="h-4 w-4" />
              </span>
              <div>
                <h2 class="text-sm font-semibold text-ink-900">SEO 与收录就绪度</h2>
                <p class="text-[11px] text-ink-400">网站级 Sitemap、Open Graph、SSR 与结构化数据状态</p>
              </div>
            </div>
            <span
              class="rounded-full border px-2.5 py-1 font-mono text-xs font-semibold tabular-nums"
              :class="scoreBadgeClass(overview.seo.score)"
            >
              {{ overview.seo.score }} / 100
            </span>
          </div>

          <!-- Compact Site-Level SEO Metrics -->
          <div class="grid grid-cols-3 gap-2.5">
            <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3">
              <div class="text-[11px] text-ink-400">可收录 URL</div>
              <div class="mt-1 font-serif text-lg font-semibold tabular-nums text-ink-900">
                {{ overview.seo.sitemap_url_count }}
              </div>
              <div class="mt-1 flex items-center gap-2 text-[10px]">
                <a href="/sitemap.xml" target="_blank" class="font-mono text-ink-600 underline underline-offset-2 hover:text-accent-600">
                  sitemap
                </a>
                <a href="/robots.txt" target="_blank" class="font-mono text-ink-600 underline underline-offset-2 hover:text-accent-600">
                  robots
                </a>
              </div>
            </div>

            <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3">
              <div class="text-[11px] text-ink-400">结构化数据</div>
              <div class="mt-1 font-serif text-base font-semibold text-emerald-700">JSON-LD</div>
              <div class="mt-1 text-[10px] text-ink-400">全站公开页已注入</div>
            </div>

            <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-3">
              <div class="text-[11px] text-ink-400">后台防抓取</div>
              <div class="mt-1 font-serif text-base font-semibold text-emerald-700">Noindex</div>
              <div class="mt-1 text-[10px] text-ink-400">后台 / 登录已屏蔽</div>
            </div>
          </div>

          <!-- Site-Level SEO Checklist -->
          <ul class="space-y-2">
            <li
              v-for="item in overview.seo.checks"
              :key="item.key"
              class="flex items-start gap-2.5 rounded-xl border px-3 py-2 text-xs"
              :class="
                item.status === 'ok'
                  ? 'border-paper-200/80 bg-paper-50/40'
                  : 'border-amber-200/80 bg-amber-50/50'
              "
            >
              <span
                class="mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold"
                :class="
                  item.status === 'ok'
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-amber-200 text-amber-900'
                "
              >
                {{ item.status === 'ok' ? '✓' : '!' }}
              </span>
              <div class="min-w-0 flex-1">
                <div class="font-medium text-ink-900">{{ item.label }}</div>
                <div class="mt-0.5 text-[11px] leading-relaxed text-ink-500">{{ item.detail }}</div>
              </div>
            </li>
          </ul>
        </div>

        <!-- Card B: Cloud Storage & Image CDN (Qiniu + Local Dual-Write) -->
        <div class="flex flex-1 flex-col justify-between space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
          <div class="space-y-3.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2.5">
                <span
                  class="flex h-9 w-9 items-center justify-center rounded-xl"
                  :class="overview.storage.qiniu_enabled ? 'bg-sky-50 text-sky-700' : 'bg-stone-100 text-ink-700'"
                >
                  <Cloud class="h-4 w-4" />
                </span>
                <div>
                  <h2 class="text-sm font-semibold text-ink-900">云存储与图床</h2>
                  <p class="text-[11px] text-ink-400">七牛云 Kodo 加速 + 本地双存自动兜底</p>
                </div>
              </div>
              <span
                class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium"
                :class="
                  overview.storage.qiniu_enabled
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                    : 'border-paper-300 bg-paper-50 text-ink-600'
                "
              >
                <span
                  class="h-1.5 w-1.5 rounded-full"
                  :class="overview.storage.qiniu_enabled ? 'bg-emerald-500' : 'bg-stone-400'"
                />
                {{ overview.storage.qiniu_enabled ? '七牛云 + 本地双存' : '仅本地存储' }}
              </span>
            </div>

            <div class="grid grid-cols-3 gap-2.5">
              <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5">
                <div class="text-[10px] text-ink-400">当前策略</div>
                <div class="mt-0.5 truncate text-xs font-semibold text-ink-900">
                  {{ overview.storage.qiniu_enabled ? 'CDN 优先' : '本地直出' }}
                </div>
                <div class="mt-0.5 text-[10px] text-emerald-700">本地常备副本</div>
              </div>
              <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5">
                <div class="text-[10px] text-ink-400">本地图片副本</div>
                <div class="mt-0.5 truncate text-xs font-semibold tabular-nums text-ink-900">
                  {{ overview.storage.local_file_count }} 个文件
                </div>
                <div class="mt-0.5 font-mono text-[10px] text-ink-400">{{ overview.storage.local_size_mb }} MB</div>
              </div>
              <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5">
                <div class="text-[10px] text-ink-400">归档与命名</div>
                <div class="mt-0.5 truncate text-xs font-semibold text-ink-900">年/月/日分目录</div>
                <div class="mt-0.5 text-[10px] text-ink-400">日期 + 6 位随机</div>
              </div>
            </div>

            <div
              v-if="overview.storage.qiniu_enabled"
              class="space-y-1 rounded-xl border border-emerald-200/70 bg-emerald-50/40 px-3 py-2.5 text-[11px] text-ink-600"
            >
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="truncate">
                  <strong class="font-medium text-ink-800">加速域名：</strong>
                  <span class="font-mono">{{ overview.storage.qiniu_domain }}</span>
                </span>
                <span class="shrink-0 font-mono text-[10px] text-ink-500">
                  {{ overview.storage.qiniu_bucket }} · {{ overview.storage.qiniu_region }}
                </span>
              </div>
              <div class="text-ink-500">容灾机制已就绪：若七牛云失效，前台自动秒切本地副本并触发熔断保护。</div>
            </div>
            <div
              v-else
              class="rounded-xl border border-paper-200 bg-paper-50/60 px-3 py-2.5 text-[11px] leading-relaxed text-ink-500"
            >
              尚未开启七牛云加速：配置后新上传图片自动双写至本地与七牛云，历史图片支持一键同步，云端异常时自动回退本地。
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 border-t border-paper-200/80 pt-3 text-xs">
            <span class="text-[11px] text-ink-400">
              {{ qiniuProbeMsg || (overview.storage.qiniu_enabled ? '可随时验证上传与 CDN 回读延迟' : '开启后可显著提升全站封面加载速度') }}
            </span>
            <div class="flex items-center gap-2">
              <button
                v-if="overview.storage.qiniu_enabled"
                type="button"
                :disabled="testingQiniu"
                class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1 text-xs font-medium text-ink-700 transition hover:border-ink-900 hover:bg-white disabled:opacity-50"
                @click="quickTestQiniu"
              >
                {{ testingQiniu ? '测试中...' : '测速连通性' }}
              </button>
              <NuxtLink
                to="/admin/storage"
                class="rounded-lg bg-ink-900 px-3 py-1 text-xs font-medium text-paper-50 transition hover:bg-ink-700"
              >
                {{ overview.storage.qiniu_enabled ? '管理云存储' : '去配置七牛云 →' }}
              </NuxtLink>
            </div>
          </div>
        </div>
      </div>

      <!-- Right Column: System Health & Security Shield -->
      <div class="flex flex-col justify-between space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
        <div class="space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2.5">
              <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-stone-100 text-ink-800">
                <ShieldCheck class="h-4 w-4" />
              </span>
              <div>
                <h2 class="text-sm font-semibold text-ink-900">站点健康与安全防护</h2>
                <p class="text-[11px] text-ink-400">实时数据库探活、存储占用与全链路安全审计</p>
              </div>
            </div>
            <div class="flex items-center gap-2">
              <NuxtLink
                to="/admin/security"
                class="rounded-full border border-paper-300 bg-paper-50 px-2.5 py-1 text-[11px] font-medium text-ink-700 transition hover:border-ink-900 hover:bg-white"
              >
                防刷策略 →
              </NuxtLink>
              <span
                class="rounded-full border px-2.5 py-1 font-mono text-xs font-semibold tabular-nums"
                :class="scoreBadgeClass(overview.security.score)"
              >
                安全 {{ overview.security.score }} / 100
              </span>
            </div>
          </div>

          <!-- Runtime Health Micro-Grid -->
          <div class="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
            <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5">
              <div class="text-[10px] text-ink-400">数据库引擎</div>
              <div class="mt-0.5 truncate text-xs font-semibold text-ink-900">{{ overview.health.db_engine }}</div>
              <div class="mt-0.5 font-mono text-[10px] text-emerald-700">延迟 {{ overview.health.db_latency_ms }} ms</div>
            </div>

            <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5">
              <div class="text-[10px] text-ink-400">数据与附件占用</div>
              <div class="mt-0.5 truncate text-xs font-semibold tabular-nums text-ink-900">
                {{ overview.health.db_size_mb }} + {{ overview.health.uploads_size_mb }} MB
              </div>
              <div class="mt-0.5 text-[10px] text-ink-400">附件 {{ overview.health.uploads_file_count }} 个文件</div>
            </div>

            <div class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5">
              <div class="text-[10px] text-ink-400">运行时环境</div>
              <div class="mt-0.5 truncate text-xs font-semibold text-ink-900">
                Python {{ overview.health.python_version }}
              </div>
              <div class="mt-0.5 text-[10px] text-ink-400">
                {{ overview.health.debug ? '开发模式' : '生产模式' }}
              </div>
            </div>

            <NuxtLink
              to="/admin/notifications"
              class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5 transition hover:border-ink-400"
            >
              <div class="text-[10px] text-ink-400">邮件服务（SMTP）</div>
              <div
                class="mt-0.5 truncate text-xs font-semibold"
                :class="overview.health.smtp_configured ? 'text-emerald-700' : 'text-amber-700'"
              >
                {{ overview.health.smtp_configured ? '已配置外发' : '本地日志模式' }}
              </div>
              <div class="mt-0.5 text-[10px] text-ink-400">点击配置 →</div>
            </NuxtLink>

            <NuxtLink
              to="/admin/appearance"
              class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5 transition hover:border-ink-400"
            >
              <div class="text-[10px] text-ink-400">一言语录池</div>
              <div class="mt-0.5 truncate text-xs font-semibold text-ink-900">
                {{ overview.health.hitokoto_enabled ? `已启 ${overview.health.hitokoto_enabled_count} 个源` : '仅用预设库' }}
              </div>
              <div class="mt-0.5 text-[10px] text-ink-400">可测速排序 →</div>
            </NuxtLink>

            <NuxtLink
              to="/admin/appearance"
              class="rounded-xl border border-paper-200 bg-paper-50/70 p-2.5 transition hover:border-ink-400"
            >
              <div class="text-[10px] text-ink-400">全站开放状态</div>
              <div class="mt-0.5 truncate text-xs font-semibold text-ink-900">
                注册{{ overview.health.allow_registration ? '开' : '关' }} · 评论{{ overview.health.allow_comments ? '开' : '关' }}
              </div>
              <div class="mt-0.5 text-[10px] text-ink-400">管理开关 →</div>
            </NuxtLink>
          </div>

          <!-- Security Checklist -->
          <ul class="space-y-2">
            <li
              v-for="item in overview.security.checks"
              :key="item.key"
              class="flex items-start gap-2.5 rounded-xl border px-3 py-2 text-xs"
              :class="
                item.status === 'ok'
                  ? 'border-paper-200/80 bg-paper-50/40'
                  : 'border-amber-200/80 bg-amber-50/50'
              "
            >
              <span
                class="mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold"
                :class="
                  item.status === 'ok'
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-amber-200 text-amber-900'
                "
              >
                {{ item.status === 'ok' ? '✓' : '!' }}
              </span>
              <div class="min-w-0 flex-1">
                <div class="font-medium text-ink-900">{{ item.label }}</div>
                <div class="mt-0.5 text-[11px] leading-relaxed text-ink-500">{{ item.detail }}</div>
              </div>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <!-- Row 3: All Works Management -->
    <section id="admin-works-section" class="scroll-mt-16 rounded-2xl border border-paper-300/80 bg-white p-5 sm:p-6">
      <div class="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 class="text-sm font-semibold text-ink-900">
            全站作品管理
            <span class="ml-1.5 text-xs font-normal text-ink-400">（共 {{ worksTotal }} 部）</span>
          </h2>
          <p class="mt-0.5 text-xs text-ink-400">管理首页推荐位、手动调整浏览与点赞、快速下架违规作品</p>
        </div>
        <div class="flex items-center gap-2">
          <input
            v-model="q"
            type="search"
            placeholder="搜索作品标题..."
            class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs focus:border-ink-900 focus:bg-white focus:outline-none sm:w-52"
            @keyup.enter="searchWorks"
          />
          <button
            class="shrink-0 rounded-xl bg-ink-900 px-3.5 py-1.5 text-xs font-medium text-paper-50 hover:bg-ink-700"
            @click="searchWorks"
          >
            搜索
          </button>
        </div>
      </div>

      <!-- Quick Filter Pills -->
      <div class="mb-4 flex flex-wrap items-center gap-1.5 text-xs">
        <button
          v-for="f in workFilters"
          :key="f.value"
          type="button"
          class="rounded-full border px-3 py-1 transition"
          :class="
            workFilter === f.value
              ? 'border-ink-900 bg-ink-900 text-paper-50'
              : 'border-paper-300 bg-paper-50 text-ink-600 hover:border-ink-500 hover:bg-white'
          "
          @click="setWorkFilter(f.value)"
        >
          {{ f.label }}
        </button>
      </div>

      <div v-if="worksLoading" class="py-10 text-center text-sm text-ink-400">加载作品列表中...</div>
      <div v-else-if="works.length" class="divide-y divide-paper-200">
        <div
          v-for="w in works"
          :key="w.id"
          class="flex flex-col justify-between gap-3 py-3.5 sm:flex-row sm:items-center"
        >
          <div class="flex min-w-0 flex-1 items-center gap-3.5">
            <div
              v-if="w.cover_url"
              class="h-14 w-10 shrink-0 overflow-hidden rounded-lg border border-paper-200 bg-paper-100"
            >
              <SmartImg :src="w.cover_url" :alt="w.title" loading="lazy" class="h-full w-full object-cover" />
            </div>
            <div
              v-else
              class="flex h-14 w-10 shrink-0 items-center justify-center rounded-lg border border-dashed border-paper-300 bg-paper-50 text-[10px] text-ink-400"
            >
              无封
            </div>

            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span
                  class="rounded-full px-2 py-0.5 font-medium"
                  :class="w.work_type === 'single' ? 'bg-stone-100 text-stone-700' : 'bg-amber-50 text-amber-800'"
                >
                  {{ w.work_type === 'single' ? singleLabel : collectionLabel }}
                </span>
                <span class="rounded-full border px-2 py-0.5" :class="statusMeta(w.status).cls">
                  {{ statusMeta(w.status).label }}
                </span>
                <span v-if="w.is_featured" class="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800">首页精选</span>
                <span v-if="w.category" class="rounded-full bg-paper-200/80 px-2 py-0.5 text-ink-600">{{ w.category.name }}</span>
                <span class="text-ink-400">作者：{{ w.author.nickname }}</span>
              </div>
              <div class="mt-1 truncate font-serif text-sm font-semibold text-ink-900">{{ w.title }}</div>
              <div class="mt-0.5 flex flex-wrap items-center gap-2.5 text-xs text-ink-400">
                <span>{{ formatWords(w.word_count) }}</span>
                <span>·</span>
                <span>浏览 {{ formatCount(w.view_count) }}</span>
                <span>·</span>
                <span>点赞 {{ formatCount(w.like_count) }}</span>
                <span>·</span>
                <span>评论 {{ formatCount(w.comment_count || 0) }}</span>
              </div>
            </div>
          </div>

          <div class="flex shrink-0 flex-wrap items-center gap-1.5 text-xs">
            <button
              class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1 text-ink-700 transition hover:border-ink-900 hover:bg-white"
              @click="openMetaModal(w)"
            >
              改作者/时间
            </button>
            <button
              class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1 text-ink-700 transition hover:border-ink-900 hover:bg-white"
              @click="openMetricsModal(w)"
            >
              调浏览/点赞
            </button>
            <button
              v-if="w.status === 'published'"
              class="rounded-lg border px-2.5 py-1 transition"
              :class="w.is_featured ? 'border-amber-300 bg-amber-50 text-amber-800' : 'border-paper-300 text-ink-600 hover:border-ink-900'"
              @click="toggleFeatured(w)"
            >
              {{ w.is_featured ? '取消精选' : '设为精选' }}
            </button>
            <button
              v-if="w.status === 'published'"
              class="rounded-lg border border-rose-200 px-2.5 py-1 text-rose-600 transition hover:bg-rose-50"
              @click="unpublishWork(w)"
            >
              下架
            </button>
            <NuxtLink
              v-if="w.status === 'published'"
              :to="w.work_type === 'single' ? `/singles/${w.id}` : `/collections/${w.id}`"
              class="rounded-lg border border-paper-300 px-2.5 py-1 text-ink-600 transition hover:border-ink-900"
            >
              查看
            </NuxtLink>
          </div>
        </div>
      </div>
      <div v-else class="py-10 text-center text-sm text-ink-400">当前筛选条件下暂无作品</div>

      <div v-if="worksTotal > worksPageSize" class="mt-2 border-t border-paper-200/80">
        <NumberPagination
          :page="worksPage"
          :page-size="worksPageSize"
          :total="worksTotal"
          @change="changeWorksPage"
        />
      </div>
    </section>

    <!-- Adjust View/Like Metrics Modal -->
    <div v-if="editingWork" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-[1px]" @click="editingWork = null" />
      <form
        class="relative z-10 w-full max-w-sm space-y-4 rounded-2xl border border-paper-300 bg-white p-6 shadow-2xl"
        @submit.prevent="saveMetrics"
      >
        <div>
          <h3 class="font-serif text-lg font-semibold text-ink-900">调整浏览量与点赞量</h3>
          <p class="mt-0.5 truncate text-xs text-ink-500">《{{ editingWork.title }}》</p>
        </div>

        <div class="space-y-3">
          <div>
            <label class="mb-1 block text-xs font-medium text-ink-700">浏览量</label>
            <input
              v-model.number="metricsForm.view_count"
              type="number"
              min="0"
              max="100000000"
              required
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-ink-700">点赞量</label>
            <input
              v-model.number="metricsForm.like_count"
              type="number"
              min="0"
              max="100000000"
              required
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-paper-300 px-4 py-2 text-xs text-ink-600"
            @click="editingWork = null"
          >
            取消
          </button>
          <button
            type="submit"
            :disabled="savingMetrics"
            class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
          >
            {{ savingMetrics ? '保存中...' : '保存调整' }}
          </button>
        </div>
      </form>
    </div>

    <!-- Adjust Work Author & Published Time Modal -->
    <div v-if="metaWork" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-[1px]" @click="metaWork = null" />
      <form
        class="relative z-10 w-full max-w-md space-y-4 rounded-2xl border border-paper-300 bg-white p-6 shadow-2xl"
        @submit.prevent="saveWorkMeta"
      >
        <div>
          <h3 class="font-serif text-lg font-semibold text-ink-900">调整作品作者与发布时间</h3>
          <p class="mt-0.5 truncate text-xs text-ink-500">《{{ metaWork.title }}》</p>
        </div>

        <div class="space-y-3.5">
          <div>
            <label class="mb-1 block text-xs font-medium text-ink-700">所属作者</label>
            <input
              v-model="authorSearch"
              type="search"
              placeholder="输入昵称或邮箱快速筛选作者..."
              class="mb-2 w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <select
              v-model.number="metaForm.author_id"
              required
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            >
              <option v-for="u in filteredAdminUsers" :key="u.id" :value="u.id">
                {{ u.nickname }}（{{ u.email }}）
              </option>
            </select>
          </div>

          <div>
            <label class="mb-1 block text-xs font-medium text-ink-700">发布时间（本地时间）</label>
            <input
              v-model="metaForm.published_at_local"
              type="datetime-local"
              class="w-full rounded-xl border border-paper-300 bg-paper-50 px-3.5 py-2 text-sm focus:border-ink-900 focus:bg-white focus:outline-none"
            />
            <p class="mt-1 text-[11px] text-ink-400">留空则不修改原发布时间；修改后首页按发布/更新时间排序会自动生效。</p>
          </div>

          <label
            v-if="metaWork.work_type === 'collection'"
            class="flex cursor-pointer items-center gap-2 rounded-xl border border-paper-200 bg-paper-50/70 px-3 py-2 text-xs text-ink-700"
          >
            <input v-model="metaForm.sync_last_chapter_at" type="checkbox" class="h-4 w-4 accent-ink-900" />
            <span>同步调整文集「最近更新时间」（用于调整首页排序位置）</span>
          </label>
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-paper-300 px-4 py-2 text-xs text-ink-600"
            @click="metaWork = null"
          >
            取消
          </button>
          <button
            type="submit"
            :disabled="savingMeta"
            class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700 disabled:opacity-50"
          >
            {{ savingMeta ? '保存中...' : '保存修改' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  BookOpen,
  CheckCircle2,
  Cloud,
  Globe,
  Heart,
  RefreshCw,
  Settings,
  ShieldCheck,
  Users,
} from 'lucide-vue-next'
import type { AdminUser, WorkCard } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

interface DiagnosticCheck {
  key: string
  label: string
  status: 'ok' | 'warn'
  detail: string
}

interface AdminOverviewData {
  stats: {
    users_total: number
    role_counts: {
      super_admin: number
      editor: number
      featured_author: number
      author: number
    }
    singles_published: number
    collections_published: number
    chapters_published: number
    drafts_total: number
    total_words: number
    pending_reviews: number
    pending_featured_applications?: number
    comments_total: number
    views_total: number
    likes_total: number
    weekly_published: number
  }
  seo: {
    score: number
    site_url: string
    has_description: boolean
    has_keywords: boolean
    sitemap_url_count: number
    checks: DiagnosticCheck[]
  }
  storage: {
    qiniu_enabled: boolean
    qiniu_bucket: string
    qiniu_domain: string
    qiniu_region: string
    qiniu_key_prefix: string
    local_size_mb: number
    local_file_count: number
    naming_rule: string
  }
  health: {
    status: 'healthy' | 'warning'
    db_ok: boolean
    db_latency_ms: number
    db_engine: string
    db_size_mb: number
    uploads_size_mb: number
    uploads_file_count: number
    uptime_seconds: number
    python_version: string
    env: string
    debug: boolean
    smtp_configured: boolean
    qiniu_enabled: boolean
    qiniu_domain: string
    hitokoto_enabled: boolean
    hitokoto_enabled_count: number
    allow_registration: boolean
    allow_comments: boolean
  }
  security: {
    score: number
    checks: DiagnosticCheck[]
  }
}

const { singleLabel, collectionLabel } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const overview = ref<AdminOverviewData | null>(null)
const works = ref<WorkCard[]>([])
const worksTotal = ref(0)
const worksPage = ref(1)
const worksPageSize = 6
const worksLoading = ref(false)
const loading = ref(false)
const q = ref('')
const workFilter = ref<'all' | 'published' | 'featured' | 'single' | 'collection'>('all')
const editingWork = ref<WorkCard | null>(null)
const savingMetrics = ref(false)
const metaWork = ref<WorkCard | null>(null)
const savingMeta = ref(false)
const adminUsers = ref<AdminUser[]>([])
const authorSearch = ref('')
const metaForm = reactive({
  author_id: 0,
  published_at_local: '',
  sync_last_chapter_at: true,
})
const testingQiniu = ref(false)
const qiniuProbeMsg = ref('')
const metricsForm = reactive({ view_count: 0, like_count: 0 })

const filteredAdminUsers = computed(() => {
  const kw = authorSearch.value.trim().toLowerCase()
  const list = adminUsers.value
  if (!kw) return list
  const matched = list.filter(
    (u) => u.nickname.toLowerCase().includes(kw) || u.email.toLowerCase().includes(kw),
  )
  // Always keep currently selected author selectable
  if (metaForm.author_id && !matched.some((u) => u.id === metaForm.author_id)) {
    const cur = list.find((u) => u.id === metaForm.author_id)
    if (cur) matched.unshift(cur)
  }
  return matched
})

function toDatetimeLocalValue(iso?: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function openMetaModal(w: WorkCard) {
  metaWork.value = w
  authorSearch.value = ''
  metaForm.author_id = w.author.id
  metaForm.published_at_local = toDatetimeLocalValue(w.published_at || w.created_at)
  metaForm.sync_last_chapter_at = true
  if (adminUsers.value.length === 0) {
    try {
      const res = await request<{ items: AdminUser[] } | AdminUser[]>('/admin/users', {
        query: { page: 1, page_size: 200 },
      })
      adminUsers.value = Array.isArray(res) ? res : (res.items || [])
    } catch {
      adminUsers.value = []
    }
  }
}

async function saveWorkMeta() {
  if (!metaWork.value) return
  savingMeta.value = true
  try {
    const payload: Record<string, any> = {
      author_id: metaForm.author_id,
      sync_last_chapter_at: metaForm.sync_last_chapter_at,
    }
    if (metaForm.published_at_local) {
      const parsed = new Date(metaForm.published_at_local)
      if (!Number.isNaN(parsed.getTime())) {
        payload.published_at = parsed.toISOString()
      }
    }
    await request(`/admin/works/${metaWork.value.id}/meta`, {
      method: 'PATCH',
      body: payload,
    })
    toast.success('作品作者与发布时间已更新')
    metaWork.value = null
    await loadAll()
  } catch (err) {
    toast.error(extractErrorMessage(err, '更新失败'))
  } finally {
    savingMeta.value = false
  }
}

async function quickTestQiniu() {
  testingQiniu.value = true
  qiniuProbeMsg.value = ''
  try {
    const res = await request<{ ok: boolean; message: string }>('/admin/storage/test-qiniu', { method: 'POST', body: {} })
    qiniuProbeMsg.value = res.message
    if (res.ok) toast.success(res.message)
    else toast.error(res.message)
  } catch (err) {
    toast.error(extractErrorMessage(err, '测速失败'))
  } finally {
    testingQiniu.value = false
  }
}

const workFilters = computed(() => [
  { value: 'all' as const, label: '全部作品' },
  { value: 'published' as const, label: '已发布' },
  { value: 'featured' as const, label: '首页精选' },
  { value: 'single' as const, label: singleLabel.value },
  { value: 'collection' as const, label: collectionLabel.value },
])

function ratioPercent(num: number, den: number): number {
  if (!den) return 100
  return Math.min(100, Math.round((num / den) * 100))
}

function scoreBadgeClass(score: number): string {
  if (score >= 85) return 'border-emerald-200 bg-emerald-50 text-emerald-700'
  if (score >= 60) return 'border-amber-200 bg-amber-50 text-amber-800'
  return 'border-rose-200 bg-rose-50 text-rose-700'
}

function formatUptime(sec: number): string {
  const s = Math.max(0, Math.floor(sec || 0))
  const days = Math.floor(s / 86400)
  const hours = Math.floor((s % 86400) / 3600)
  const mins = Math.floor((s % 3600) / 60)
  if (days > 0) return `${days} 天 ${hours} 小时`
  if (hours > 0) return `${hours} 小时 ${mins} 分钟`
  if (mins > 0) return `${mins} 分钟`
  return `${s} 秒`
}

function openMetricsModal(w: WorkCard) {
  editingWork.value = w
  metricsForm.view_count = Number(w.view_count || 0)
  metricsForm.like_count = Number(w.like_count || 0)
}

async function saveMetrics() {
  if (!editingWork.value) return
  savingMetrics.value = true
  try {
    await request(`/admin/works/${editingWork.value.id}/metrics`, {
      method: 'PATCH',
      body: {
        view_count: Math.max(0, Math.floor(Number(metricsForm.view_count || 0))),
        like_count: Math.max(0, Math.floor(Number(metricsForm.like_count || 0))),
      },
    })
    toast.success('浏览量与点赞量已更新')
    editingWork.value = null
    await loadAll()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    savingMetrics.value = false
  }
}

async function loadWorks(targetPage = worksPage.value) {
  worksLoading.value = true
  try {
    const query: Record<string, any> = {
      page: targetPage,
      page_size: worksPageSize,
    }
    if (q.value.trim()) query.q = q.value.trim()
    if (workFilter.value === 'published') query.status = 'published'
    if (workFilter.value === 'featured') query.is_featured = true
    if (workFilter.value === 'single' || workFilter.value === 'collection') {
      query.work_type = workFilter.value
    }
    const res = await request<{ items: WorkCard[]; total: number; page: number; page_size: number }>('/admin/works', {
      query,
    })
    if (res.items.length === 0 && targetPage > 1 && res.total > 0) {
      const prevPage = Math.max(1, Math.ceil(res.total / worksPageSize))
      worksPage.value = prevPage
      await loadWorks(prevPage)
      return
    }
    works.value = res.items
    worksTotal.value = res.total
    worksPage.value = res.page
  } finally {
    worksLoading.value = false
  }
}

function setWorkFilter(val: 'all' | 'published' | 'featured' | 'single' | 'collection') {
  workFilter.value = val
  worksPage.value = 1
  loadWorks(1)
}

function searchWorks() {
  worksPage.value = 1
  loadWorks(1)
}

function changeWorksPage(targetPage: number) {
  worksPage.value = targetPage
  loadWorks(targetPage)
  if (import.meta.client) {
    nextTick(() => {
      document.getElementById('admin-works-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }
}

async function loadAll() {
  loading.value = true
  try {
    const [ov] = await Promise.all([
      request<AdminOverviewData>('/admin/overview'),
      loadWorks(),
    ])
    overview.value = ov
  } catch (err) {
    toast.error(extractErrorMessage(err))
  } finally {
    loading.value = false
  }
}

onMounted(loadAll)

async function toggleFeatured(w: WorkCard) {
  try {
    await request(`/editor/works/${w.id}/feature`, {
      method: 'PATCH',
      body: { is_featured: !w.is_featured, featured_order: w.featured_order || 0 },
    })
    toast.success(w.is_featured ? '已取消首页精选' : '已设为首页精选')
    await loadWorks()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function unpublishWork(w: WorkCard) {
  const reason = prompt(`请输入下架《${w.title}》的原因：`, '内容不符合站点规范')
  if (!reason) return
  try {
    await request('/editor/review', {
      method: 'POST',
      body: { target_type: 'work', target_id: w.id, action: 'unpublish', reason },
    })
    toast.success('作品已下架')
    await loadAll()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}
</script>
