# 素笺文学 · 完整技术架构与开发运维文档（v1.0）

[English](./TECHNICAL_DESIGN.en.md) | **简体中文**

> 本文档对应项目当前 **v1.0** 完整实现，涵盖系统架构、目录结构、数据库模型、RBAC 权限与审稿状态机、七牛云双存容灾、全站 SEO、安全纵深防护、全量 API 清单以及本地/生产部署运维指南。

---

## 1. 技术栈与设计原则

### 1.1 核心技术栈

| 层级 | 选型 | 版本 / 关键库 | 选型说明 |
| :--- | :--- | :--- | :--- |
| **前端框架** | Nuxt 3+ (Vue 3) | `nuxt ^3.16.2`、`vue ^3.5`、`typescript ^5.7` | 公开阅读页 SSR 直出利于 SEO 与首屏速度；后台与创作台采用 SPA 模式降低服务端负担 |
| **样式与图标** | Tailwind CSS + Lucide | `@nuxtjs/tailwindcss ^6.13`、`lucide-vue-next` | 暖纸色调（`paper-*` / `ink-*` / `accent-*`）极简阅读排版，移动优先响应式 |
| **富文本编辑器** | Tiptap | `@tiptap/vue-3`、`starter-kit`、`placeholder` | 轻量干净的 HTML 输出，无冗余内联样式 |
| **后端框架** | Python FastAPI | `fastapi >=0.115`、`uvicorn[standard]` | 异步高并发、自动 Pydantic 校验与 OpenAPI 契约 |
| **ORM 与数据库** | SQLAlchemy 2.0 Async | `aiosqlite`（开发）、`asyncpg`（生产 PostgreSQL 16） | 本地零配置 SQLite WAL 启动；生产切环境变量即无缝运行 PostgreSQL |
| **认证与加密** | PyJWT + pwdlib + bcrypt | `pyjwt`、`pwdlib[argon2]`、`bcrypt` | 无状态 JWT + 数据库可撤销 Refresh Token；Argon2 主加密 + 兼容 WordPress 历史密码哈希 |
| **安全与图像处理** | nh3 + Pillow + httpx | `nh3`（Rust HTML 清洗）、`pillow`、`httpx`、`aiosmtplib` | 严格 XSS 白名单净化、上传图片重编码为 WebP 去 EXIF、全异步外联请求 |
| **生产网关与部署** | Docker Compose + Caddy / 1Panel | `caddy:2-alpine` / OpenResty | 自动 HTTPS、Zstd/Gzip 压缩、统一安全响应头与静态资源直出 |

### 1.2 为什么当前阶段「免 Redis」？
- 验证码与刷新令牌存储于数据库表（`email_verification_codes`、`refresh_tokens`），低频高可靠、免去额外中间件运维与内存开销；
- 高频防刷采用后端进程内有界滑动窗口限流器（`SlidingWindowLimiter`）；
- 一言日签采用后端小时级内存缓存 + 前端 `localStorage` 本地缓存；
- 架构已保持核心业务（登录态、作品、图床）完全无状态，未来扩展至多机负载均衡时，仅需切换托管 PostgreSQL 并按需将限流器接入 Redis 即可平滑演进。

---

## 2. 系统总体架构

### 2.1 请求流与部署拓扑

```mermaid
flowchart TB
    Client["读者 / 作者 / 管理员浏览器（桌面 & 移动端）"]
    CDN["七牛云 Kodo + CDN（图片优先加速）"]
    Gateway["反代网关：Caddy / 1Panel OpenResty（HTTPS / 安全头 / Gzip）"]
    Nuxt["Nuxt 3 Nitro 服务（:3000）\n· 公开页 SSR + JSON-LD + /sitemap.xml + /robots.txt\n· 同源代理 /api/v1/** 与 /uploads/**"]
    FastAPI["FastAPI 异步服务（:8000）\n· 业务 API / 限流 / CSRF / XSS 清洗\n· 邮件通知 / 一言测速 / 七牛云双写"]
    DB[("PostgreSQL 16（生产）\nSQLite WAL（本地开发）")]
    Disk[("本地磁盘 uploads/\n（按 YYYY/MM/DD 双存兜底）")]

    Client -->|"优先加载图片（失效自动回退网关 /uploads）"| CDN
    Client --> Gateway
    Gateway -->|"/api/v1/*"| FastAPI
    Gateway -->|"/uploads/*"| Disk
    Gateway -->|"页面与 SEO 路由"| Nuxt
    Nuxt -->|"SSR 内部直连"| FastAPI
    FastAPI --> DB
    FastAPI -->|"本地先写"| Disk
    FastAPI -->|"异步双写镜像"| CDN
```

### 2.2 渲染模式分层（[nuxt.config.ts](../frontend/nuxt.config.ts)）
- **SSR 服务端直出**：首页 `/`、单篇列表 `/singles`、文集列表 `/collections`、单篇阅读 `/singles/:id`、文集详情 `/collections/:id`、章节阅读 `/collections/:id/chapters/:chapterId`、作者主页 `/author/:id`。
- **CSR 纯客户端模式（`ssr: false` + `X-Robots-Tag: noindex`）**：创作工作台 `/studio/**`、管理后台 `/admin/**`、认证页 `/auth/**`。
- **同源 Cookie 机制**：开发环境由 Nitro 路由 [api/v1/[...path].ts](../frontend/server/routes/api/v1/%5B...path%5D.ts) 将 API 代理至后端，生产环境由 Caddy / OpenResty 同域转发，彻底消除跨站 Cookie 兼容问题。

---

## 3. 项目目录结构

```text
sujian-novel/
├── .env.example                # Docker Compose 生产环境变量模板
├── .gitignore                  # 忽略本地 DB、上传目录、虚拟环境、依赖与 .env 密钥
├── .github/workflows/ci.yml    # GitHub Actions 自动化构建检查
├── Caddyfile                   # 生产网关配置（HTTPS、安全头、静态缓存、反代）
├── LICENSE                     # MIT 开源协议
├── docker-compose.yml          # 一键生产编排（PostgreSQL + FastAPI + Nuxt + Caddy）
├── start-dev.ps1               # Windows 本地一键启动脚本
├── README.md                   # English README
├── README.zh-CN.md             # 简体中文说明文档
├── docs/
│   ├── TECHNICAL_DESIGN.md     # 完整技术架构文档（中文）
│   └── TECHNICAL_DESIGN.en.md  # Full Technical Architecture & Ops Guide (English)
├── backend/
│   ├── Dockerfile              # Python 3.12-slim 容器镜像
│   ├── pyproject.toml          # Python 依赖声明（含 [postgres] 扩展）
│   ├── .env.example            # 环境变量模板
│   └── app/
│       ├── main.py             # FastAPI 实例、Lifespan、自动列迁移、安全与 CSRF 中间件
│       ├── core/
│       │   ├── config.py       # Pydantic Settings 配置与启动时间记录
│       │   ├── security.py     # JWT、Cookie、Argon2 与 WordPress 密码兼容校验
│       │   ├── deps.py         # 当前用户提取与 RBAC 角色守卫依赖
│       │   ├── rate_limit.py   # 有界内存滑动窗口限流器与安全 IP 解析
│       │   ├── sanitizer.py    # nh3 HTML 净化、字数统计、正文节选与安全 URL 校验
│       │   └── cache_hook.py   # Nuxt 缓存失效通知钩子
│       ├── db/
│       │   ├── base.py         # SQLAlchemy Base、跨库 IDType / JSONType / UTCDateTime
│       │   └── session.py      # 异步引擎（自动配置 SQLite WAL / PG 连接池）
│       ├── models/             # ORM 数据模型（user / taxonomy / work / community / enums）
│       ├── schemas/            # Pydantic 请求与响应契约（auth / work / community）
│       ├── services/
│       │   ├── seed.py         # 首次启动幂等种子数据初始化
│       │   ├── work_helpers.py # 作品卡片批量组装（无 N+1）、站点配置读取、文集统计聚合
│       │   ├── storage.py      # 七牛云 Kodo 签名上传、本地双写、年/月/日命名、连接测试与同步
│       │   ├── backup.py       # 整站备份与定时调度引擎（SQLite/PG + 附件打包、本机/七牛云双存与份数循环清理）
│       │   ├── anti_abuse.py   # 防恶意注册/评论引擎、SVG 算术验证码、Turnstile 校验、临时邮箱与 IP 黑名单
│       │   ├── quote_client.py # 多源一言/诗词异步测速、SSRF 防护、小时缓存
│       │   ├── email.py        # SMTP 异步发信（验证码、待审提醒、过审通知）
│       │   └── audit.py        # 管理操作审计日志记录
│       └── api/v1/
│           ├── router.py       # 汇总挂载 6 大路由模块至 /api/v1
│           ├── public.py       # 公开内容、首页、Sitemap 数据、浏览/点赞、公开评论
│           ├── auth.py         # 验证码、注册、登录、刷新、退出、重置密码、个人资料
│           ├── studio.py       # 创作者单篇/文集/章节草稿、提交、封面上传、审稿记录
│           ├── community.py    # 评论发布/删除、云端书架与阅读进度
│           ├── editor.py       # 审稿待审计数/队列/详情/审批、精选设置、删评
│           └── admin.py        # 站点概览体检、用户管理、分页作品管理、分类标签、配置、图床、审计
└── frontend/
    ├── Dockerfile              # Node 22-alpine 多阶段构建镜像
    ├── nuxt.config.ts          # Nuxt 配置与 SSR/SPA 路由规则
    ├── tailwind.config.ts      # 纸质暖色主题色板与字体定义
    ├── tsconfig.json           # TypeScript 配置
    ├── app.vue                 # 根组件（首屏拉取会话与站点配置、动态 Favicon）
    ├── types/index.ts          # 全站 TypeScript 业务模型定义
    ├── composables/            # useApi / useAuth / useSiteConfig / useMediaUrl / usePageSeo / useReaderSettings / useFormat / usePendingReviewCount / useToast
    ├── middleware/             # auth.ts / editor.ts / admin.ts 路由权限守卫
    ├── layouts/                # default.vue（前台）/ reader.vue（沉浸阅读）/ dashboard.vue（后台工作台）
    ├── components/             # WorkCard / SmartImg / SiteLogo / SiteChronicleWidget / CommentSection / NumberPagination / editor/* / reader/*
    ├── pages/                  # index / singles / collections / author / auth / studio / admin
    └── server/
        ├── middleware/security-headers.ts  # Nitro 全站安全响应头与后台 noindex
        ├── api/_internal/revalidate.post.ts
        └── routes/
            ├── robots.txt.ts               # 动态生成 robots.txt
            ├── sitemap.xml.ts              # 动态生成 XML Sitemap
            ├── api/v1/[...path].ts         # 开发态 API 代理
            └── uploads/[...path].ts        # 上传文件代理（含路径穿越拦截）
```

---

## 4. 数据库设计

### 4.1 跨数据库兼容设计（[base.py](../backend/app/db/base.py)、[session.py](../backend/app/db/session.py)）
- **自增主键 `IDType`**：PostgreSQL 使用 `BIGINT`，SQLite 使用 `INTEGER`（保证 `AUTOINCREMENT` 兼容）；
- **JSON 字段 `JSONType`**：PostgreSQL 使用 `JSONB`，SQLite 使用 `JSON`；
- **时区一致 `UTCDateTime`**：入库统一转为 UTC，出库自动补齐 `timezone.utc` 信息，彻底规避 SQLite 丢失时区导致的 8 小时相对时间偏移；
- **SQLite 自动开启 WAL 模式**（`PRAGMA journal_mode=WAL` + `foreign_keys=ON`）；
- **启动自动列迁移**（[main.py](../backend/app/main.py) `_ensure_schema_columns`）：对存量数据库安全幂等补齐新增字段（如 `works.like_count`、`work_contents.draft_cover_url`、`work_contents.draft_tag_names`、`comments.reply_to_user_id`）。

### 4.2 数据表总览（共 14 张核心表）

| 模块 | 表名 | 关键字段与索引 | 职责说明 |
| :--- | :--- | :--- | :--- |
| **用户与认证** | `users` | `email(unique)`, `password_hash`, `nickname`, `role`, `is_active`, `avatar_url`, `bio` | 用户账号、身份角色与资料 |
| | `email_verification_codes` | `email`, `purpose`, `code_hash`, `ip_address`, `expires_at`, `used_at` | 注册/找回密码 6 位 OTP 哈希（10 分钟有效） |
| | `refresh_tokens` | `user_id`, `token_hash(unique)`, `user_agent`, `ip_address`, `expires_at`, `revoked_at` | 14 天可撤销刷新令牌，支持刷新轮换 |
| **分类与标签** | `categories` | `name`, `slug(unique)`, `scope(single/collection/both)`, `sort_order`, `is_active` | 后台自定义分类体系 |
| | `tags` | `name(unique)`, `slug(unique)`, `is_featured`, `usage_count`, `created_by` | 预设与作者自定义标签，支持合并 |
| | `work_tags` | `(work_id, tag_id)` 联合主键 | 作品与标签多对多关联（单作品上限 8 个） |
| **作品与正文** | `works` | `work_type(single/collection)`, `author_id`, `category_id`, `title`, `summary`, `cover_url`, `status`, `serial_status`, `word_count`, `view_count`, `like_count`, `is_featured`, `published_at`, `last_chapter_at` | 单篇与文集主表（索引：`ix_works_public_feed`、`ix_works_author_status`） |
| | `work_contents` | `work_id(PK)`, `content_html`, `draft_title`, `draft_summary`, `draft_cover_url`, `draft_tag_names`, `draft_content_html`, `has_pending_revision` | 单篇正文与草稿；同时承载单篇及文集已发布修订待审草稿 |
| | `chapters` | `work_id`, `title`, `sort_order`, `word_count`, `status`, `published_at` | 文集下属章节元信息与排序 |
| | `chapter_contents` | `chapter_id(PK)`, `content_html`, `draft_title`, `draft_content_html`, `has_pending_revision` | 章节正文与修订隔离草稿 |
| **互动与治理** | `comments` | `work_id`, `chapter_id`, `user_id`, `parent_id`, `reply_to_user_id`, `content`, `status` | 评论与二级楼中楼回复（保留 `@reply_to_user`） |
| | `bookmarks` | `(user_id, work_id)` 联合主键, `last_chapter_id`, `scroll_ratio` | 云端书架与阅读位置同步 |
| | `work_likes` | `(user_id, work_id)` 联合主键 | 登录用户点赞防重复记录 |
| | `review_records` | `target_type`, `target_id`, `author_id`, `reviewer_id`, `action`, `reason` | 编辑审核通过/退回/下架历史记录 |
| **配置与审计** | `site_settings` | `key(PK)`, `value(JSON)`, `updated_by` | 全局配置中心（5 个主 Key，见下文） |
| | `audit_logs` | `actor_id`, `action`, `target_type`, `target_id`, `detail(JSON)`, `ip_address` | 管理员与编辑敏感操作审计轨迹 |

### 4.3 `site_settings` 配置中心 Key 结构
后台所有设置通过 `PUT /api/v1/admin/settings` **按 Key 增量合并**，拆分为 5 个独立命名空间，互不覆盖：
1. `site_info`：站点名称、规范域名 `site_url`、SEO 关键词、首页主标题/小标语、简介、公告、页脚、备案号、单篇/文集称呼与频道描述、分页条数、简介字数上限、自定义文字/图片 Logo、上线日期、一言刷新周期与多源接口池、预设语录库；
2. `features`：开放注册、开放评论、允许自定义标签、首页站点纪事显示开关、以及**已发布作品修改审稿开关**（`review_published_body_edit`、`review_published_meta_edit`）；
3. `smtp`：发信主机、端口、SSL/TLS、账号、密码（接口返回时自动脱敏为 `password_set: true`）；
4. `review_notifications`：待审邮件通知开关、通知对象（超管手动邮箱 / 全体编辑 / 指定编辑与超管用户）及审核通过自动通知作者开关；
5. `storage`：七牛云 Kodo 启用开关、AK、SK（接口脱敏为 `qiniu_secret_key_set: true`）、Bucket、Region、自定义上传域名、CDN 加速域名、目录前缀与样式后缀；
6. `security`：人机验证模式（`none / math / turnstile`）、触发场景、Cloudflare Turnstile 密钥（接口脱敏为 `turnstile_secret_key_set: true`）、临时邮箱拦截、邮箱域名黑/白名单、同 IP 每日注册上限、评论敏感词库、外链拦截、复读去重、新号冷静期、评论限流、应急先审后发开关与 IP/CIDR 黑名单。

---

## 5. 权限体系与内容审核流

### 5.1 五角色 RBAC 权限矩阵

| 能力 | 游客 | 作者 (`author`) | 特约作者 (`featured_author`) | 编辑 (`editor`) | 超级管理员 (`super_admin`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 浏览公开作品、本地排版、游客点赞 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 发表评论与回复、云端书架同步 | — | ✅ | ✅ | ✅ | ✅ |
| 创作单篇/文集/章节、保存草稿与预览 | — | ✅ | ✅ | ✅ | ✅ |
| 投稿发布无需编辑审核（免审直出） | — | — | ✅ | ✅ | ✅ |
| 审稿队列、通过/退回/下架、精选推荐、删评 | — | — | — | ✅ | ✅ |
| 站点概览体检、用户角色、分类标签、全站配置与图床 | — | — | — | — | ✅ |

### 5.2 投稿校验与已发布作品修改审稿策略

```mermaid
stateDiagram-v2
    [*] --> draft: 创建草稿（任意字段均可保存）
    draft --> pending_review: 普通作者提交（校验必填项）
    draft --> published: 特约/编辑/超管提交（免审直出）
    pending_review --> published: 编辑审核通过（可选发邮通知作者）
    pending_review --> rejected: 编辑填写理由退回
    rejected --> pending_review: 作者修改后重新提交
    published --> published: 分类/连载状态调整（始终免审直出）
    published --> pending_revision: 普通作者修正正文或基础信息（按后台开关分流）
    pending_revision --> published: 编辑审核通过（原子替换线上版本）
    pending_revision --> published: 编辑退回修订（线上仍保留原版）
    published --> unpublished: 编辑/超管违规下架
```

- **草稿与投稿必填规则**：
  - 保存草稿（含每 20 秒自动保存）**不拦截任何缺项**；
  - **单篇提交发布**：必填 `分类` + `封面图` + `正文`；`导语/简介` 选填（留空时首页卡片自动调用 `extract_excerpt` 展示正文开头 3 行）；
  - **文集提交发布**：必填 `分类` + `封面图` + `简介`（且不超过后台设定的 `summary_max_length`）。
- **已发布作品修改规则（普通作者）**：
  - **固定免审**：单篇调整「分类」、文集调整「分类」与「连载状态」保存即刻生效；
  - **后台可配开关**（`/admin/appearance`）：
    - `review_published_body_edit`：控制修改已发布单篇/章节的「标题与正文」是否进入修订队列；
    - `review_published_meta_edit`：控制修改已发布作品的「封面、简介、标签与文集名称」是否进入修订队列；
  - 修订待审期间，新改内容隔离存在 `work_contents` / `chapter_contents` 的 `draft_*` 字段中，前台读者不受影响；审核通过后原子覆盖线上字段并清空草稿占位。

---

## 6. 认证鉴权与 WordPress 密码兼容机制

### 6.1 双令牌 Cookie 认证（[security.py](../backend/app/core/security.py)、[auth.py](../backend/app/api/v1/auth.py)）
- **Access Token**：JWT（`HS256`，默认 60 分钟），写入 `HttpOnly; SameSite=Lax; Path=/` Cookie（`sujian_access`）；
- **Refresh Token**：48 字节高熵随机串，仅将加盐 SHA-256 哈希存入 `refresh_tokens` 表，写入 `HttpOnly; SameSite=Lax; Path=/api/v1/auth` Cookie（`sujian_refresh`，默认 14 天）；
- **刷新轮换（Rotation）**：调用 `/api/v1/auth/refresh` 时吊销旧 Refresh Token 并签发新一对令牌；前端 [useApi.ts](../frontend/composables/useApi.ts) 遇 `401` 自动单飞（single-flight）静默刷新并重试原请求。

### 6.2 WordPress 历史密码无缝兼容
为支持从旧 WordPress 站点直接平滑迁移老用户，[security.py](../backend/app/core/security.py) 在 `verify_password` 中实现了零常驻开销的多格式识别：
- **新站原生**：`Argon2id`（`pwdlib`）；
- **WordPress 2.5～6.7**：纯 Python 实现标准 `phpass`（`$P$` / `$H$` 迭代 MD5 + `ITOA64` 编码）；
- **WordPress 6.8+**：`$wp$2y$`（按 WP 6.8 规范使用密钥 `wp-sha384` 进行 HMAC-SHA384 + Base64 预哈希后做 bcrypt 校验）；
- **标准 bcrypt**：`$2y$` / `$2b$` / `$2a$`；
- **静默升级**：老用户首次登录验证通过后，`login` 接口在同一次数据库事务中自动将 `user.password_hash` 重写为原生 Argon2id，后续登录完全走原生链路。

---

## 7. 图片双写云存储与自动容灾（七牛云 + 本地）

### 7.1 归档目录与统一命名（[storage.py](../backend/app/services/storage.py)）
- 所有上传图片（封面最大宽 `960px` WebP 84%，图标 `256×256` RGBA WebP 92%）均由 Pillow 重编码并剥离 EXIF；
- 按北京时间（UTC+8）自动按年/月/日分三级目录，文件名统一重命名为 **`YYYYMMDD` + 6 位随机小写字母 + `.webp`**（带冲突重试）：
  - 本地路径：`backend/uploads/covers/2026/12/21/20261221asdfgh.webp`
  - 数据库存储：`/uploads/covers/2026/12/21/20261221asdfgh.webp`
  - 七牛云 Key：`{prefix}covers/2026/12/21/20261221asdfgh.webp`

### 7.2 双写与三级容灾机制
1. **上传双写**：`save_image_dual` 始终**先落本地磁盘**，再使用纯 Python 生成官方七牛云 Kodo HMAC-SHA1 Upload Token，通过 `httpx` 异步镜像上传至所选区域节点（支持 `z0 / cn-east-2 / z1 / z2 / na0 / as0 / custom`）。若七牛云超时或异常，记录告警并自动降级返回本地路径，**绝不阻断投稿**。
2. **动态路由与前端秒级回退**（[useMediaUrl.ts](../frontend/composables/useMediaUrl.ts)、[SmartImg.vue](../frontend/components/SmartImg.vue)）：
   - 全站所有封面、Logo、Favicon 与 SEO `og:image` 均通过 `useMediaUrl` 动态解析：开启七牛云时拼接 CDN 外链域名，关闭或更换域名立即全站生效，无需改动数据库；
   - `<SmartImg>` 监听 `error` 事件：单图在七牛云加载失败时，立即切换回本地 `/uploads/...` 副本；若连续 3 次 CDN 失败，客户端自动触发 **5 分钟熔断**，后续图片直接走本地直出。
3. **后台运维工具**（`/admin/storage`）：提供「端到端测试七牛云连接（真实探针上传 + CDN 回读测速）」与「一键递归同步全部历史本地图片到七牛云」。

---

## 8. 全站 SEO 体系与「站点纪事」设计

### 8.1 SEO 完整链路
- **动态引擎入口**：
  - [sitemap.xml.ts](../frontend/server/routes/sitemap.xml.ts)：调用后端 `/api/v1/public/sitemap-data`，实时生成包含首页、频道页、全部已发布单篇、文集、已发布章节与作者主页的标准 XML Sitemap（缓存 10 分钟）；
  - [robots.txt.ts](../frontend/server/routes/robots.txt.ts)：允许抓取公开页，屏蔽 `/admin`、`/studio`、`/auth`、`/api/`，并声明 `Sitemap` 绝对地址；
  - [security-headers.ts](../frontend/server/middleware/security-headers.ts)：对管理后台、创作工作台与认证路由额外下发 `X-Robots-Tag: noindex, nofollow, noarchive`。
- **结构化元数据**（[usePageSeo.ts](../frontend/composables/usePageSeo.ts)）：
  - 全站公开页统一注入 `canonical`、Open Graph（`og:*`）、Twitter Card 以及 Schema.org JSON-LD（首页 `WebSite` + `SearchAction`、列表 `CollectionPage`、单篇 `Article`、文集 `Book`、章节 `Chapter`、作者 `Person`）；站内搜索结果页自动标记 `noindex`。

### 8.2 首页「站点纪事」与多源一言池
- **视觉适配**（[SiteChronicleWidget.vue](../frontend/components/SiteChronicleWidget.vue)）：桌面端 3 栏 Bento 布局（纸间日签 + 6 张独立文库统计卡 + 珊瑚红/琥珀金/薄荷翠三环渐变时光盘）；手机端隐藏时钟并压缩为左右并排的紧凑两栏。
- **多源容灾语录池**（[quote_client.py](../backend/app/services/quote_client.py)）：支持配置多个外部一言/今日诗词 JSON 或纯文本接口、手动调整优先级、异步非阻塞 DNS 防 SSRF 并发测速、按顺序容灾或随机轮询；后台设定整点小时自动刷新缓存，前台点击日签框可即时手动换一句，外部全超时自动切换预设语录库。

---

## 9. 安全纵深防护清单

| 防护层 | 实现位置 | 防护策略 |
| :--- | :--- | :--- |
| **防恶意注册与评论风控** | [anti_abuse.py](../backend/app/services/anti_abuse.py)、[HumanVerify.vue](../frontend/components/HumanVerify.vue)、[security.vue](../frontend/pages/admin/security.vue) | 内置无状态 SVG 算术验证码（防重放）与可选 Cloudflare Turnstile、隐藏蜜罐、100+ 一次性临时邮箱拦截、域名黑/白名单、同 IP 每日注册上限、敏感词库、评论外链/复读/冷静期风控、IP/CIDR 封禁与应急「评论先审后发」队列 |
| **速率限制与防爆破** | [rate_limit.py](../backend/app/core/rate_limit.py)、[auth.py](../backend/app/api/v1/auth.py)、[community.py](../backend/app/api/v1/community.py)、[public.py](../backend/app/api/v1/public.py) | 登录（IP 15次/5分钟 + 单账号连错 6 次锁定 10 分钟 + 防邮箱枚举恒定耗时校验）、OTP 试错（8次/10分钟）、注册（8次/小时）、密码重置（10次/10分钟）、评论（6条/分钟/人）、点赞（30次/分钟/IP）、浏览（80次/分钟/IP）、封面上传（25次/5分钟/人）；仅对回环/内网反代信任 `X-Forwarded-For` |
| **CSRF 防护** | [main.py](../backend/app/main.py) | `SameSite=Lax` Cookie + 写操作（`POST/PUT/PATCH/DELETE`）强制校验 `Origin`/`Referer` 来源匹配允许列表或同源 Host |
| **XSS 与 URL 注入** | [sanitizer.py](../backend/app/core/sanitizer.py) | 正文严格经 Rust `nh3` 白名单标签/属性清洗，外链自动附加 `noopener noreferrer nofollow`；封面/头像/Logo/站点域名经 `sanitize_safe_url` 校验阻断 `javascript:` / `data:` |
| **SSRF 与路径穿越** | [quote_client.py](../backend/app/services/quote_client.py)、[storage.py](../backend/app/services/storage.py)、[uploads/[...path].ts](../frontend/server/routes/uploads/%5B...path%5D.ts) | 外部接口与图床域名解析校验拦截内网/回环/保留 IP；Nitro 上传代理拦截 `..`、`\` 与空字节 |
| **上传与请求体保护** | [main.py](../backend/app/main.py)、[studio.py](../backend/app/api/v1/studio.py) | 全局 8MB 请求体硬上限（超限返回 413）；上传图片经 Pillow 解析重编码并抹除 EXIF，阻断伪造后缀与木马夹带 |
| **三层安全响应头** | [main.py](../backend/app/main.py)、[security-headers.ts](../frontend/server/middleware/security-headers.ts)、[Caddyfile](../Caddyfile) | 全链路输出 `X-Content-Type-Options: nosniff`、`X-Frame-Options: SAMEORIGIN`、`Referrer-Policy`、`Permissions-Policy`、`Cross-Origin-Opener-Policy`、`X-Permitted-Cross-Domain-Policies`、生产 HSTS，并对鉴权/后台 API 附加 `Cache-Control: no-store, private` |

---

## 10. REST API 接口总览

基础前缀：`/api/v1`（另有后端探活 `GET /health` 与前端 Nitro 路由 `/robots.txt`、`/sitemap.xml`）。

### 10.1 公开接口（`/public`）
| 方法与路径 | 说明 |
| :--- | :--- |
| `GET /public/site` | 返回非敏感 `site_info`、`features`、`storage`（CDN 路由配置） |
| `GET /public/home` | 首页聚合数据（精选、最新单篇/文集、分类、标签、站点统计） |
| `GET /public/works` | 公开作品分页列表（支持 `work_type`、`category`、`tag`、`q`、`sort=latest/popular`、`page`、`page_size`） |
| `GET /public/works/{work_id}` | 单篇/文集公开详情（含章节目录、当前用户书架与点赞态） |
| `GET /public/collections/{work_id}/chapters/{chapter_id}` | 章节阅读内容及同文集上下章导航 |
| `POST /public/works/{work_id}/view` | 浏览量 +1（带 IP 限流） |
| `POST /public/works/{work_id}/like` | 点赞/取消点赞（登录走 DB 联合主键，游客走前端记忆 + IP 限流） |
| `GET /public/taxonomy` | 公开有效分类与标签列表 |
| `GET /public/authors/{author_id}` | 作者主页信息与公开发表作品列表 |
| `GET /public/comments` | 作品/章节可见评论及二级回复树 |
| `GET /public/quote` | 站点纪事日签语录（按周期缓存，支持 `force=true` 手动刷新） |
| `GET /public/captcha` | 生成带一次性防重放 HMAC 签名的轻量 SVG 算术图形验证码（IP 限流） |
| `GET /public/sitemap-data` | 供 Nitro 生成动态 `sitemap.xml` 的轻量公开 URL 列表 |

### 10.2 认证与个人资料（`/auth`）
| 方法与路径 | 说明 |
| :--- | :--- |
| `POST /auth/send-code` | 发送注册/找回密码邮箱验证码（60s 单邮箱 + 15次/小时 IP 限流） |
| `POST /auth/register` | 邮箱验证码注册（默认授予 `author` 身份） |
| `POST /auth/login` | 登录签发双 Cookie（兼容 WordPress 历史密码自动升级、6 次失败锁定） |
| `POST /auth/refresh` | 刷新令牌轮换 |
| `POST /auth/logout` | 吊销当前 Refresh Token 并清除 Cookie |
| `POST /auth/reset-password` | 邮箱验证码重置密码并吊销所有历史会话 |
| `GET /auth/session` | 静默会话探测（访客与登录态均返回 HTTP 200，避免 SSR 401 噪音） |
| `GET /auth/me` · `PATCH /auth/me` · `POST /auth/me/avatar` | 个人中心：读取/更新昵称与简介、上传 `256×256` WebP 头像（走七牛云+本地双存） |
| `POST /auth/change-password` | 校验原密码后修改密码，自动保持当前设备会话并踢下其他旧设备 |
| `POST /auth/change-email/send-code` · `POST /auth/change-email/confirm` | 校验当前密码并向新邮箱发送 6 位验证码完成安全换绑 |
| `GET /auth/sessions` · `POST /auth/sessions/revoke-others` | 查看活跃登录设备列表 / 一键退出其他所有设备 |

### 10.3 创作工作台（`/studio`，需登录）
| 方法与路径 | 说明 |
| :--- | :--- |
| `GET /studio/works` · `POST /studio/works` | 列出我的作品 / 新建单篇或文集草稿 |
| `GET /studio/works/{id}` · `DELETE /studio/works/{id}` | 读取草稿与线上详情 / 永久删除作品 |
| `PATCH /studio/works/{id}` | 更新作品基础信息（已发布文集分类/连载状态免审，其余按开关分流） |
| `PUT /studio/works/{id}/draft` | 保存单篇草稿（支持自动保存，分类调整免审生效） |
| `POST /studio/works/{id}/submit` | 提交发布或编辑审核（强校验必填项） |
| `POST /studio/works/{id}/chapters` · `PATCH /studio/works/{id}/chapters/reorder` | 新建章节草稿 / 调整章节顺序 |
| `GET /studio/chapters/{id}` · `PUT /studio/chapters/{id}/draft` · `POST /studio/chapters/{id}/submit` · `DELETE /studio/chapters/{id}` | 章节草稿读取、保存、提交审核与删除 |
| `GET /studio/tags` · `POST /studio/tags` | 搜索与自定义创建标签 |
| `POST /studio/uploads/cover` | 上传封面图（WebP 优化 + 年/月/日命名 + 七牛云本地双写） |
| `GET /studio/reviews` | 查看个人稿件审稿反馈记录 |

### 10.4 互动与书架（需登录）
- `POST /comments` · `DELETE /comments/{id}`：发表主评/回复/楼中楼回复（受风控引擎保护，应急模式下进入待审队列）；评论者本人、所属作品作者或编辑/超管可删评，删除顶层主评自动连带软删除其全部子回复；
- `GET /bookmarks` · `PUT /bookmarks/{work_id}` · `DELETE /bookmarks/{work_id}`：书架管理与阅读章节/滚动进度同步。

### 10.5 编务审稿（`/editor`，需 `editor` 或 `super_admin`）
- `GET /editor/queue/count`：待审总数（侧边栏与顶栏红点徽章数据源）；
- `GET /editor/queue` · `GET /editor/queue/{target_type}/{target_id}`：待审队列（含单篇/文集/章节新稿与修订版）及新旧版对比详情；
- `POST /editor/review`：审批通过（可选发邮通知作者）、退回修改或下架，自动记录 `review_records` 与 `audit_logs`；
- `PATCH /editor/works/{id}/feature` · `DELETE /editor/comments/{id}`：精选推荐设置与评论治理。

### 10.6 超级管理员（`/admin`，仅 `super_admin`）
- `GET /admin/overview` · `GET /admin/stats`：站点概览全景数据（核心 KPI、网站级 SEO 评分、云存储状态、DB 延迟与存储占用、6 维安全态势）；
- `GET /admin/works` · `PATCH /admin/works/{id}/metrics`：服务端分页全站作品管理（默认 6 条/页）与浏览/点赞手动调整；
- `GET /admin/users` · `PATCH /admin/users/{id}/role` · `PATCH /admin/users/{id}/status`：用户检索、角色升降级与启停用；
- `GET/POST/PATCH/DELETE /admin/categories` · `GET/POST/PATCH/DELETE /admin/tags` · `POST /admin/tags/merge`：分类全生命周期与标签合并治理；
- `GET /admin/settings` · `PUT /admin/settings`：全站配置读取与分区增量保存；
- `POST /admin/settings/test-review-email` · `POST /admin/uploads/logo` · `POST /admin/quotes/test`：测试审稿邮件、上传站点图标、并发测速一言接口池；
- `POST /admin/storage/test-qiniu` · `POST /admin/storage/sync-qiniu`：七牛云上传+外链回读探活、一键同步本地历史图片；
- `GET/PUT /admin/backups(/config)` · `POST /admin/backups/run` · `GET /admin/backups/{filename}/download` · `DELETE /admin/backups/{filename}`：整站备份策略配置（本机/七牛云/双份、定时频率与保留份数）、一键手动备份、下载与删除；
- `GET /admin/comments/pending` · `POST /admin/comments/{id}/moderate`：待审评论队列查看与一键放行/拦截删除；
- `GET /admin/audit-logs` · `PUT /admin/audit-logs/retention` · `POST /admin/audit-logs/cleanup`：服务端数字分页/搜索/按操作筛选审计日志、配置自动留存天数（默认永久）及手动一键清理历史日志。

---

## 11. 环境变量与生产部署运维指南

### 11.1 关键环境变量（后端）

| 变量名 | 本地默认值 | 生产必改建议 |
| :--- | :--- | :--- |
| `ENV` / `DEBUG` | `development` / `true` | 生产务必设 `production` / `false`（关闭 `/docs`） |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/novel.db` | 生产切为 `postgresql+asyncpg://user:pass@host:5432/novel_db` |
| `JWT_SECRET_KEY` | 本地开发占位串 | **必改**：生成 ≥64 位高熵随机密钥（`openssl rand -hex 32`） |
| `COOKIE_SECURE` | `false` | HTTPS 部署务必设 `true`（同步开启 HSTS 响应头） |
| `CORS_ORIGINS` | `http://localhost:3000,...` | 生产设为正式域名，如 `https://your-domain.com` |
| `EMAIL_DEV_MODE` | `true` | 生产设 `false` 并在后台「邮件与通知」填好 SMTP |
| `DEFAULT_ADMIN_EMAIL` / `PASSWORD` | `admin@sujian.com` / `Admin123456!` | 首次部署前修改为强密码，或上线后立即重置 |
| `UPLOAD_DIR` / `MAX_COVER_SIZE_MB` | `./uploads` / `5` | 容器内挂载持久化卷 `/app/uploads` |

### 11.2 推荐服务器配置与部署方式
- **推荐起步配置**：**2 核 4G、40GB+ SSD**（并开启 2GB Swap 防止前端打包瞬间峰值 OOM），配合七牛云 CDN 即可承载日均数万级阅读访问。
- **方式 A · Docker Compose + Caddy 一键部署（裸机无面板）**：
  - 在项目根目录准备 `.env`（参考 [docker-compose.yml](../docker-compose.yml) 变量），执行 `docker compose up -d --build`，Caddy 自动签发并续期 HTTPS 证书。
- **方式 B · 1Panel 面板 + Docker 部署（最推荐个人站长）**：
  - 在 1Panel 编排中仅启动 `postgres`、`backend`、`frontend`（去掉 `caddy`，前后端绑定 `127.0.0.1:3000` 与 `127.0.0.1:8000`）；
  - 在 1Panel 网站管理中通过 OpenResty 配置域名、自动 HTTPS 与反向代理（`/api/v1/` → `127.0.0.1:8000`，`/uploads/` → 本地静态卷，`/` → `127.0.0.1:3000`）；
  - 在 1Panel「计划任务」中开启每日凌晨定时备份 PostgreSQL（`pg_dump`）与 `uploads/` 目录，并自动同步至异地对象存储。
- **后续横向扩展（多机负载均衡）**：
  - 认证、内容与图床均已无状态设计；未来需要双机高可用时，仅需将 `DATABASE_URL` 切换至同地域 VPC 的托管主备 PostgreSQL，两台应用机配置相同的 `JWT_SECRET_KEY`，前端挂接 SLB/CLB 并配置健康检查路径 `GET /health` 即可平滑升级。
