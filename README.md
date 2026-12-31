# Sujian Novel (素笺文学) — Open-Source Novel & Web-Fiction Website

**English** | [简体中文](./README.zh-CN.md)

[![Nuxt 3](https://img.shields.io/badge/Nuxt-3.16+-00DC82?logo=nuxt.js&logoColor=white)](https://nuxt.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3.5+-4FC08D?logo=vue.js&logoColor=white)](https://vuejs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **开源现代轻量化小说网站（支持短篇单篇、长篇连载、移动端沉浸式阅读、投稿审稿与完整后台）**
>
> A **modern, lightweight, secure, and mobile-first open-source novel & web-fiction website** built with **Nuxt 3+ (Vue 3 + Tailwind CSS + Tiptap)** and **Python FastAPI (SQLAlchemy 2.0 Async)**.

Zero external cache required out of the box (SQLite WAL for instant local startup, PostgreSQL 16 + Caddy / 1Panel for production), featuring a complete **5-role RBAC system**, creator draft studio, editorial review workflow, full-site SEO, Qiniu Kodo cloud storage with automatic local fallback, and an all-in-one admin dashboard.

> 📘 **Full Technical Documentation**: [English Architecture & Operations Guide](./docs/TECHNICAL_DESIGN.en.md) · [中文完整技术架构与运维文档](./docs/TECHNICAL_DESIGN.md)

---

## 🖼️ UI Preview

### Storefront & Site Chronicle (首页书城 & 站点纪事)

![Homepage Storefront](./docs/screenshots/home-desktop.png)

![Site Chronicle Widget](./docs/screenshots/chronicle-desktop.png)

### Immersive Novel Reader — Desktop & Mobile (沉浸式小说阅读器 · 桌面与移动端)

<table>
  <tr>
    <td width="72%" valign="top">
      <img src="./docs/screenshots/reader-desktop.png" alt="Desktop Immersive Novel Reader with Typography Settings" />
      <p align="center"><sub>Desktop Reader — 4 Paper Themes, Font Size, Line Height & Indentation Controls</sub></p>
    </td>
    <td width="28%" valign="top">
      <img src="./docs/screenshots/reader-mobile.png" alt="Mobile Parchment Novel Reader" />
      <p align="center"><sub>Mobile Reader (Parchment Theme) — Tap-to-Toggle Bar, TOC & Comments Drawers</sub></p>
    </td>
  </tr>
</table>

### Admin Dashboard & Editorial Review Center (站长管理后台 & 编辑审稿中心)

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="./docs/screenshots/admin-overview.png" alt="Super Admin Site Overview Dashboard" />
      <p align="center"><sub>Site Overview — Real-Time Health, SEO Score, Cloud Storage & Security Audit</sub></p>
    </td>
    <td width="50%" valign="top">
      <img src="./docs/screenshots/admin-reviews.png" alt="Editorial Review Queue" />
      <p align="center"><sub>Editorial Review Center — Cover Inspection, Live Diff Preview & One-Click Approval</sub></p>
    </td>
  </tr>
</table>

---

## ✨ Key Features

- **Minimalist Dual Content Structure**
  - Two clean content types: **Singles** (short stories, essays, standalone pieces) and **Collections** (serialized novels, essay anthologies, chaptered series). Both channel titles and descriptions are customizable in the admin panel.
  - Flexible super-admin categories, preset & author-defined tags with tag merging, optional summary for singles (automatically excerpts the opening lines on cards when left blank), and latest-chapter badges on collection cards.
- **5-Role RBAC & Editorial Workflow**
  - **Guest**: Browse public works, enjoy customizable mobile/desktop reader typography & local progress persistence, and like works without signing in.
  - **Author**: Granted upon email OTP registration. Can post comments (with 2-level nested replies, `@` mentions, delete confirmation & work-author moderation), manage their **Personal Center** (`/studio/profile`: avatar upload, profile bio, password change, email rebinding & active device session control), sync cloud bookshelves, save drafts, and submit works for review.
  - **Featured Author**: Granted by super admins. All new submissions and edits publish immediately **without moderation**.
  - **Editor**: Pending review queue with live unread badge, full-resolution cover inspection, side-by-side live vs. pending revision diff preview, approve (with optional email notification to authors) / reject with reason / unpublish, featured curation, and comment moderation.
  - **Super Admin**: Site Overview dashboard (live KPIs, SEO readiness, cloud storage & security audit, plus server-paginated work management), user role management, categories & tags, branding & ICP filing, display & policy toggles, SMTP & review alerts, Qiniu storage management, **Security & Anti-Abuse console**, **Scheduled & One-Click Site Backups** (local disk / Qiniu Cloud Kodo / dual copy with configurable schedule & retention count), and paginated audit logs with configurable retention & cleanup.
- **Mobile-First Immersive Reader**
  - Tap-to-toggle distraction-free reader bar, 4 paper-inspired reading themes (*Crisp Paper*, *Parchment*, *Mist Green*, *Night Ink*), customizable font size, line height, serif/sans-serif font, paragraph indentation, slide-up table-of-contents & comments drawers, and silent next-chapter preloading.
- **Creator Studio & Configurable Revision Policies**
  - Manual + 20-second auto-saving drafts with desktop/mobile live preview. Drafts save freely without validation blocks; mandatory checks run only on submission.
  - For published works by standard authors, category and serialization-status changes always take effect immediately; body and metadata edits can be individually toggled in the admin panel to either require secondary review (isolated in `draft_*` columns until approved) or publish directly.
- **Dual-Write Cloud Image Storage & Failover**
  - Uploads are re-encoded to WebP with EXIF stripped via Pillow, organized into `YYYY/MM/DD/` directories, and renamed uniformly to `YYYYMMDD<6-random-letters>.webp`.
  - Always writes to local disk first and mirrors asynchronously to **Qiniu Cloud Kodo + CDN**. If CDN fails or expires, `<SmartImg>` seamlessly falls back to local copies with a 5-minute client circuit breaker. Includes connection speed testing and one-click historical image sync in the admin panel.
- **Site Chronicle & Multi-Source Daily Quote Pool**
  - Responsive Bento widget on the homepage featuring daily literary quotes, live library metrics, and an animated 3-ring SVG clock (automatically compacted on mobile).
  - Configurable multi-endpoint quote pool (Hitokoto / Jinrishici JSON or plain text) with concurrent speed testing, priority ordering, hourly caching, and preset fallback quotes.
- **Built-In Anti-Abuse, SEO, Security & WordPress Password Compatibility**
  - **Anti-Malicious Registration & Comment Defense** (`/admin/security`): built-in zero-dependency SVG arithmetic captcha (stateless HMAC + replay guard, instant in China) with one-click optional **Cloudflare Turnstile** toggle, invisible honeypot, 100+ disposable email blocker, email domain blacklist/whitelist, per-IP daily signup limit, custom blocked keyword list, external URL & duplicate spam blocking, new-account cooldown, IP/CIDR blacklist, and an emergency **comment pre-moderation queue**.
  - Dynamic `/sitemap.xml`, `/robots.txt`, Canonical URLs, Open Graph, Schema.org JSON-LD (`WebSite`, `Article`, `Book`, `Chapter`, `Person`), and `X-Robots-Tag: noindex` for admin/studio/auth routes.
  - Sliding-window rate limiting & brute-force login lockout, CSRF Origin verification, 8 MB body cap, Rust `nh3` HTML XSS sanitization, safe URL & SSRF validation, and 3-layer security headers (FastAPI + Nitro + Caddy).
  - Seamless login compatibility with legacy **WordPress password hashes** (`$P$` / `$H$` phpass, WP 6.8+ `$wp$2y$`, bcrypt), silently upgrading each user to Argon2id on first sign-in.

---

## 🛠️ Tech Stack

| Layer | Technology | Highlights |
| :--- | :--- | :--- |
| **Frontend** | Nuxt 3+ · Vue 3 · TypeScript · Tailwind CSS · Tiptap | Public pages SSR for SEO & fast FCP; `/studio`, `/admin`, `/auth` in SPA mode |
| **Backend** | Python 3.11+ · FastAPI · SQLAlchemy 2.0 Async · Pydantic v2 | Fully async REST API, zero-config SQLite WAL dev & PostgreSQL 16 production |
| **Auth & Security** | PyJWT · `pwdlib[argon2]` · `bcrypt` · `nh3` · Pillow | HttpOnly dual-cookie rotation, WP hash migration, Rust XSS sanitizer, WebP re-encoding |
| **Deployment** | Docker Compose · Caddy 2 / 1Panel OpenResty | Automatic HTTPS, Zstd/Gzip compression, same-origin reverse proxy |

---

## 🚀 Quick Start (Local Development)

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** (Node 22 recommended)

### 1. Start the FastAPI Backend (`:8000`)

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

> On first startup, the backend automatically creates the SQLite database (`backend/data/novel.db`), seeds sample categories/tags/works, and creates the initial super admin account:
> - **Email**: `admin@sujian.com`
> - **Password**: `Admin123456!`
> - When `EMAIL_DEV_MODE=true` (default in local dev), email OTP codes are printed directly in the backend console and displayed in the UI for easy testing without SMTP.

### 2. Start the Nuxt 3 Frontend (`:3000`)

```bash
cd frontend
npm ci
npm run dev
```

Open **`http://localhost:3000`** in your browser:
- Public reader storefront: `/`
- Creator studio: `/studio`
- Editorial review center: `/admin/reviews`
- Super admin dashboard: `/admin`

> **Windows shortcut**: After creating `backend/.venv` and installing frontend dependencies, you can launch both services together with `.\start-dev.ps1`.

---

## 🐳 Production Deployment (Docker Compose + PostgreSQL + Caddy)

1. Copy the root environment template and fill in strong secrets:

```bash
cp .env.example .env
# Edit .env: set SITE_DOMAIN, POSTGRES_PASSWORD, JWT_SECRET_KEY, REVALIDATE_SECRET, DEFAULT_ADMIN_PASSWORD
```

2. Build and start all services (`postgres`, `backend`, `frontend`, `caddy`):

```bash
docker compose up -d --build
```

Caddy automatically provisions and renews Let's Encrypt HTTPS certificates for `SITE_DOMAIN`.

> **Using 1Panel / Baota / Existing Nginx?**
> Remove the `caddy` service from `docker-compose.yml`, expose `frontend` (`127.0.0.1:3000`) and `backend` (`127.0.0.1:8000`), and configure your reverse proxy to route `/api/v1/*` to `:8000`, `/uploads/*` to your persistent uploads volume, and `/` to `:3000`. See [docs/TECHNICAL_DESIGN.en.md](./docs/TECHNICAL_DESIGN.en.md#11-environment-variables--production-operations) for details.

---

## 📁 Project Structure

```text
sujian-novel/
├── .env.example                # Production Docker Compose environment template
├── Caddyfile                   # Caddy reverse proxy, HTTPS & security headers
├── docker-compose.yml          # Full-stack production orchestration
├── start-dev.ps1               # Windows local dev launcher
├── docs/
│   ├── TECHNICAL_DESIGN.en.md  # Technical architecture & API guide (English)
│   └── TECHNICAL_DESIGN.md     # 完整技术架构与开发运维文档 (简体中文)
├── backend/                    # Python FastAPI + SQLAlchemy Async API
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── .env.example
│   └── app/                    # core / db / models / schemas / services / api/v1
└── frontend/                   # Nuxt 3 + Vue 3 + Tailwind CSS + Tiptap
    ├── Dockerfile
    ├── nuxt.config.ts
    ├── components/
    ├── composables/
    ├── layouts/
    ├── pages/
    └── server/                 # Nitro security headers, sitemap.xml, robots.txt, proxy
```

---

## 🔒 Production Security Checklist

Before going live on a public domain, be sure to:
1. Set `ENV=production`, `DEBUG=false`, and `COOKIE_SECURE=true`.
2. Generate a strong random `JWT_SECRET_KEY` (at least 64 hex chars, e.g., `openssl rand -hex 32`) and `REVALIDATE_SECRET`.
3. Change `DEFAULT_ADMIN_PASSWORD` (or reset it immediately after first login).
4. Set `CORS_ORIGINS` to your exact HTTPS origin (e.g., `https://your-domain.com`) and configure your canonical **Site URL** in **Admin → Basic & Filing**.
5. Set `EMAIL_DEV_MODE=false` and configure SMTP in **Admin → Email & Notifications**.

---

## 📄 License

This project is open-sourced under the [MIT License](./LICENSE).
