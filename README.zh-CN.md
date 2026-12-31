# 素笺文学（Sujian Novel）— 开源现代轻量化小说网站

[English](./README.md) | **简体中文**

[![Nuxt 3](https://img.shields.io/badge/Nuxt-3.16+-00DC82?logo=nuxt.js&logoColor=white)](https://nuxt.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3.5+-4FC08D?logo=vue.js&logoColor=white)](https://vuejs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **开源现代轻量化小说网站 · 支持短篇单篇、长篇连载、移动端沉浸式阅读、作者投稿与编辑审稿后台**
>
> 一款现代、轻量、安全、注重移动端沉浸式阅读体验的开源小说与文学发布平台，基于 **Nuxt 3+ (Vue 3 + Tailwind CSS + Tiptap)** 与 **Python FastAPI (SQLAlchemy 2.0 Async)** 构建。

开箱免 Redis 依赖（本地 SQLite WAL 零配置即启，生产环境无缝切换 PostgreSQL 16 + Caddy / 1Panel），内置完整的**五角色 RBAC 权限体系**、创作草稿箱、编辑审稿中心、全站 SEO、七牛云双写图床（失效秒切本地）与一站式超级管理员后台。

> 📘 **完整技术文档**：[中文完整技术架构与运维文档](./docs/TECHNICAL_DESIGN.md) · [English Technical Architecture & Ops Guide](./docs/TECHNICAL_DESIGN.en.md)

---

## 🖼️ 界面预览

### 前台首页书城 & 站点纪事

![前台首页](./docs/screenshots/home-desktop.png)

![首页站点纪事与三环时钟](./docs/screenshots/chronicle-desktop.png)

### 沉浸式小说阅读器（桌面端 & 手机端）

<table>
  <tr>
    <td width="72%" valign="top">
      <img src="./docs/screenshots/reader-desktop.png" alt="桌面端沉浸式小说阅读器与排版设置" />
      <p align="center"><sub>桌面端阅读器 — 素纸 / 羊皮纸 / 青岚 / 夜墨 4 套主题、字号行距与首行缩进自定义</sub></p>
    </td>
    <td width="28%" valign="top">
      <img src="./docs/screenshots/reader-mobile.png" alt="手机端羊皮纸主题小说阅读器" />
      <p align="center"><sub>手机端阅读器（羊皮纸主题）— 轻点唤出工具栏、底部目录与评论抽屉</sub></p>
    </td>
  </tr>
</table>

### 超级管理员后台 & 编辑审稿中心

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="./docs/screenshots/admin-overview.png" alt="超级管理员站点概览仪表盘" />
      <p align="center"><sub>站点概览 — 实时健康探活、SEO 收录评分、云存储状态与安全体检</sub></p>
    </td>
    <td width="50%" valign="top">
      <img src="./docs/screenshots/admin-reviews.png" alt="编辑审稿中心队列与预览" />
      <p align="center"><sub>编辑审稿中心 — 封面大图查验、正文/修订对比预览与一键审批发邮</sub></p>
    </td>
  </tr>
</table>

---

## ✨ 核心特性

- **极简双形态内容结构**
  - 聚焦「单篇」（短篇小说、散文、随笔）与「文集」（长篇连载、散文集、章节合集）两大形态，频道名称与描述均可在后台自由定制。
  - 支持后台自由管理分类、预设与作者自定义标签及标签合并；单篇简介选填（留空时首页卡片自动截取正文开头 3 行展示），文集卡片直显最新章节名称。
- **五角色 RBAC 权限与审稿工作流**
  - **游客**：免登录浏览公开单篇/文集、本地阅读排版设置与阅读进度记忆、点赞。
  - **作者**：通过邮箱验证码注册自动获得，可发表评论（支持楼中楼回复、`@` 提醒、防误删二次确认；作品作者也可管理自己作品下的评论，删除主评自动连带清理子回复）、在**个人中心**（`/studio/profile`）上传头像/修改密码/换绑邮箱/管理登录设备、同步云端书架、保存草稿与投稿（需编辑审核）。
  - **特约作者**：后台授予，发布新稿与修改均**免审核直出**。
  - **编辑**：待审稿件队列（侧栏实时待审数字徽章）、封面大图查验、线上版与修订版对比预览、审核通过（可选自动发邮通知作者）/ 填写理由退回 / 下架、精选推荐与评论治理。
  - **超级管理员**：站点概览（核心数据、网站级 SEO 评分、云存储状态、数据库延迟与安全态势体检 + 服务端分页全站作品管理）、用户升降级与启停、分类与标签、基础与备案、展示与功能（含已发布稿件修订审稿开关）、邮件与通知、七牛云图床、**安全与防刷控制台**、**整站可选数据备份**（支持本机/七牛云/双份、自定义备份时间周期与保留份数自动循环清理）、带分页与留存清理策略的操作审计日志。
- **移动端优先沉浸式阅读器**
  - 单手轻点唤出/隐藏工具栏、素纸 / 羊皮纸 / 青岚 / 夜墨 4 套阅读主题、字号/行距/宋体黑体/首行缩进自由调节、底部目录与评论抽屉、下一章静默预加载。
- **创作工作台与可配置修订策略**
  - 支持手动保存 + 每 20 秒自动保存 + 桌面/手机双端实时预览；保存草稿不拦截缺项，提交发布前再校验必填项。
  - 已发布作品调整分类与连载状态始终免审直出；修改已发布正文或基础信息是否进入二次审核，可通过后台开关独立控制（修订待审期间与线上版本隔离，互不影响）。
- **七牛云 Kodo 双写图床与自动容灾**
  - 所有上传图片经 Pillow 重编码为 WebP 并清除 EXIF，按北京时间 `YYYY/MM/DD/` 分级归档，统一重命名为 `YYYYMMDD + 6 位随机小写字母.webp`。
  - 上传始终先写本地磁盘再异步镜像至七牛云；前台 `<SmartImg>` 在 CDN 失效或欠费时自动无感切回本地副本，连续异常触发 5 分钟客户端熔断保护。后台提供端到端连接测速与一键同步历史本地图片。
- **首页「站点纪事」与多源一言池**
  - 桌面端三栏 Bento 卡片（纸间日签 + 6 张独立数据卡 + 珊瑚红/琥珀金/薄荷翠三环渐变时钟），移动端自动隐藏时钟并压缩为紧凑双栏。
  - 支持配置多个外部一言 / 今日诗词 JSON 或纯文本接口、手动调序、异步并发测速、小时级缓存、点击换一句与预设语录库兜底。
- **三层防恶意注册/评论风控、全站 SEO 与 WordPress 密码兼容**
  - **防恶意注册与防垃圾评论**（`/admin/security`）：默认内置零外部依赖 **SVG 算术图形验证码**（无状态 HMAC + 一次性防重放，国内访问极快），支持后台一键切换 **Cloudflare Turnstile** 无感验证；内置隐藏蜜罐、100+ 常见一次性临时邮箱拦截、邮箱域名黑/白名单、同 IP 每日注册上限、评论敏感词库、外链 URL 拦截、10 分钟复读刷屏去重、新号冷静期、IP/CIDR 黑名单及应急「评论先审后发」队列。
  - 动态 `/sitemap.xml`、`/robots.txt`、Canonical、Open Graph、Schema.org JSON-LD 结构化数据与后台 `X-Robots-Tag: noindex`。
  - 滑动窗口限流与登录防爆破锁定、CSRF Origin 校验、8MB 请求体上限、Rust `nh3` XSS 白名单清洗、安全 URL 与 SSRF 拦截、三层安全响应头（FastAPI + Nitro + Caddy）。
  - 登录接口原生兼容 **WordPress 历史密码哈希**（`$P$` / `$H$` phpass、WP 6.8+ `$wp$2y$`、bcrypt），老用户首次登录自动静默升级为 Argon2id。

---

## 🛠️ 技术栈

| 层级 | 技术选型 | 核心亮点 |
| :--- | :--- | :--- |
| **前端** | Nuxt 3+ · Vue 3 · TypeScript · Tailwind CSS · Tiptap | 公开阅读页 SSR 直出利于 SEO 与首屏速度；后台/创作台/认证页采用 SPA 模式 |
| **后端** | Python 3.11+ · FastAPI · SQLAlchemy 2.0 Async · Pydantic v2 | 全异步 REST API，本地零配置 SQLite WAL，生产一键切换 PostgreSQL 16 |
| **安全与存储** | PyJWT · `pwdlib[argon2]` · `bcrypt` · `nh3` · Pillow | HttpOnly 双 Cookie 轮换、WP 密码迁移、Rust HTML 清洗、WebP 重编码 |
| **部署网关** | Docker Compose · Caddy 2 / 1Panel OpenResty | 自动签发续期 HTTPS、Zstd/Gzip 压缩、同源反代消除跨域 Cookie 问题 |

---

## 🚀 本地开发快速启动

### 环境要求
- **Python 3.11+**
- **Node.js 20+**（推荐 Node 22）

### 1. 启动 FastAPI 后端（默认端口 `8000`）

```bash
cd backend
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -e .
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> 首次启动会自动初始化 SQLite 数据库（`backend/data/novel.db`）、示例分类/标签/作品以及默认超级管理员账号：
> - **默认超管邮箱**：`admin@sujian.com`
> - **默认超管密码**：`Admin123456!`
> - 本地默认 `EMAIL_DEV_MODE=true`，注册/找回密码的 6 位验证码会直接打印在后端控制台并在页面提示，无需配置 SMTP 即可完整体验。

### 2. 启动 Nuxt 3 前端（默认端口 `3000`）

```bash
cd frontend
npm ci
npm run dev
```

浏览器访问 **`http://localhost:3000`** 即可体验：
- 前台首页与阅读器：`/`
- 创作者工作台：`/studio`
- 编辑审稿中心：`/admin/reviews`
- 超级管理员后台：`/admin`

> **Windows 快捷方式**：配置好 `backend/.venv` 与前端依赖后，可直接运行根目录 `.\start-dev.ps1` 同时拉起前后端。

---

## 🐳 生产环境部署（Docker Compose + PostgreSQL + Caddy）

1. 复制根目录环境变量模板并填入强随机密钥：

```bash
cp .env.example .env
# 编辑 .env，修改 SITE_DOMAIN、POSTGRES_PASSWORD、JWT_SECRET_KEY、REVALIDATE_SECRET、DEFAULT_ADMIN_PASSWORD
```

2. 一键构建并启动服务（`postgres` + `backend` + `frontend` + `caddy`）：

```bash
docker compose up -d --build
```

Caddy 将自动为 `SITE_DOMAIN` 申请并续期 Let's Encrypt HTTPS 证书。

> **使用 1Panel / 宝塔面板？**
> 可在编排中移除 `caddy` 容器，仅将前后端绑定至 `127.0.0.1:3000` 与 `127.0.0.1:8000`，由面板自带 OpenResty/Nginx 配置 HTTPS 与反代（`/api/v1/*` → `:8000`，`/uploads/*` → 本地持久化上传卷，`/` → `:3000`）。详见 [docs/TECHNICAL_DESIGN.md](./docs/TECHNICAL_DESIGN.md#11-环境变量与生产部署运维指南)。

---

## 📁 目录结构

```text
sujian-novel/
├── .env.example                # Docker Compose 生产环境变量模板
├── Caddyfile                   # Caddy 反向代理、HTTPS 与安全响应头配置
├── docker-compose.yml          # 全栈生产环境编排
├── start-dev.ps1               # Windows 本地一键开发启动脚本
├── docs/
│   ├── TECHNICAL_DESIGN.md     # 完整技术架构与运维文档（中文）
│   └── TECHNICAL_DESIGN.en.md  # Technical Architecture & Ops Guide (English)
├── backend/                    # Python FastAPI + SQLAlchemy Async 后端
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── .env.example
│   └── app/                    # core / db / models / schemas / services / api/v1
└── frontend/                   # Nuxt 3 + Vue 3 + Tailwind CSS + Tiptap 前端
    ├── Dockerfile
    ├── nuxt.config.ts
    ├── components/
    ├── composables/
    ├── layouts/
    ├── pages/
    └── server/                 # Nitro 安全头、动态 sitemap.xml / robots.txt、开发态代理
```

---

## 🔒 上线前安全检查清单

部署到公网域名之前，请务必完成以下检查：
1. 设置 `ENV=production`、`DEBUG=false` 与 `COOKIE_SECURE=true`。
2. 生成高熵随机 `JWT_SECRET_KEY`（至少 64 位十六进制字符，例如 `openssl rand -hex 32`）与 `REVALIDATE_SECRET`。
3. 修改默认超级管理员密码 `DEFAULT_ADMIN_PASSWORD`（或在首次登录后立即更改）。
4. 将 `CORS_ORIGINS` 设为正式 HTTPS 域名（如 `https://your-domain.com`），并在后台「基础与备案」中填写站点规范域名。
5. 设置 `EMAIL_DEV_MODE=false`，并在后台「邮件与通知」中配置正式 SMTP 发信参数。

---

## 📄 开源协议

本项目基于 [MIT License](./LICENSE) 开源。
