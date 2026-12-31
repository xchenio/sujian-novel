# Sujian Literary · Technical Architecture & Operations Guide (v1.0)

**English** | [简体中文](./TECHNICAL_DESIGN.md)

> This document describes the complete **v1.0** architecture of **Sujian Literary (素笺文学)**, covering the tech stack, system topology, directory layout, database schema, 5-role RBAC & editorial workflow, Qiniu Kodo dual-write storage failover, SEO pipeline, defense-in-depth security controls, full REST API reference, and production deployment operations.

---

## 1. Tech Stack & Design Principles

### 1.1 Core Stack

| Layer | Choice | Key Libraries / Versions | Rationale |
| :--- | :--- | :--- | :--- |
| **Frontend** | Nuxt 3+ (Vue 3) | `nuxt ^3.16.2`, `vue ^3.5`, `typescript ^5.7` | SSR on public reading pages for strong SEO & instant first paint; SPA mode on Studio/Admin/Auth to keep server overhead minimal |
| **Styling & Icons** | Tailwind CSS + Lucide | `@nuxtjs/tailwindcss ^6.13`, `lucide-vue-next` | Warm paper palette (`paper-*` / `ink-*` / `accent-*`), clean reading typography, mobile-first layout |
| **Rich Text Editor** | Tiptap | `@tiptap/vue-3`, `starter-kit`, `placeholder` | Lightweight, semantic HTML output free of bloated inline styles |
| **Backend** | Python FastAPI | `fastapi >=0.115`, `uvicorn[standard]` | Async high concurrency, Pydantic v2 validation, clean OpenAPI contracts |
| **ORM & Database** | SQLAlchemy 2.0 Async | `aiosqlite` (dev), `asyncpg` (prod PostgreSQL 16) | Zero-config SQLite WAL startup locally; switch one env var for production PostgreSQL |
| **Auth & Crypto** | PyJWT + pwdlib + bcrypt | `pyjwt`, `pwdlib[argon2]`, `bcrypt` | Stateless JWT + revocable DB refresh tokens; Argon2id primary hashing with legacy WordPress hash compatibility |
| **Security & Media** | nh3 + Pillow + httpx | `nh3` (Rust HTML sanitizer), `pillow`, `httpx`, `aiosmtplib` | Strict XSS allowlist sanitization, WebP re-encoding with EXIF stripping, fully async outbound I/O |
| **Gateway & Ops** | Docker Compose + Caddy / 1Panel | `caddy:2-alpine` / OpenResty | Auto HTTPS, Zstd/Gzip compression, uniform security headers, direct static upload serving |

### 1.2 Why No Redis Out of the Box?
- OTP verification codes (`email_verification_codes`) and revocable refresh tokens (`refresh_tokens`) are persisted in SQL tables—low frequency, durable, and zero extra middleware memory footprint.
- High-frequency anti-abuse controls use an in-process bounded sliding-window rate limiter (`SlidingWindowLimiter`).
- Daily quote caching uses an in-memory hourly backend cache paired with client-side `localStorage`.
- Core auth, content, and image routing are completely stateless; when scaling horizontally to multiple app instances in the future, simply point `DATABASE_URL` to a managed HA PostgreSQL instance and optionally swap the rate-limiter backend to Redis.

---

## 2. System Architecture

### 2.1 Request Flow & Deployment Topology

```mermaid
flowchart TB
    Client["Reader / Author / Admin Browser (Desktop & Mobile)"]
    CDN["Qiniu Cloud Kodo + CDN (Primary Image Delivery)"]
    Gateway["Reverse Proxy: Caddy / 1Panel OpenResty (HTTPS / Headers / Gzip)"]
    Nuxt["Nuxt 3 Nitro Server (:3000)\n- Public SSR + JSON-LD + /sitemap.xml + /robots.txt\n- Dev Same-Origin Proxy for /api/v1/** & /uploads/**"]
    FastAPI["FastAPI Async API (:8000)\n- Business APIs / Rate Limit / CSRF / XSS Sanitizer\n- Async SMTP / Quote Pool / Qiniu Dual-Write"]
    DB[("PostgreSQL 16 (Prod)\nSQLite WAL (Local Dev)")]
    Disk[("Local Disk uploads/\n(YYYY/MM/DD Fallback Copy)")]

    Client -->|"Load images via CDN (auto fallback to /uploads)"| CDN
    Client --> Gateway
    Gateway -->|"/api/v1/*"| FastAPI
    Gateway -->|"/uploads/*"| Disk
    Gateway -->|"Pages & SEO routes"| Nuxt
    Nuxt -->|"Internal SSR calls"| FastAPI
    FastAPI --> DB
    FastAPI -->|"Write local first"| Disk
    FastAPI -->|"Async mirror upload"| CDN
```

### 2.2 Rendering Mode Split ([nuxt.config.ts](../frontend/nuxt.config.ts))
- **SSR (Server-Side Rendered)**: Home `/`, singles directory `/singles`, collections directory `/collections`, single reader `/singles/:id`, collection detail `/collections/:id`, chapter reader `/collections/:id/chapters/:chapterId`, author profile `/author/:id`.
- **CSR (`ssr: false` + `X-Robots-Tag: noindex`)**: Creator Studio `/studio/**`, Admin Dashboard `/admin/**`, Auth pages `/auth/**`.
- **Same-Origin Cookie Strategy**: During development, Nitro routes [api/v1/[...path].ts](../frontend/server/routes/api/v1/%5B...path%5D.ts) proxy API calls to FastAPI; in production, Caddy / OpenResty proxies `/api/v1/*` on the same domain, eliminating cross-site cookie issues.

---

## 3. Directory Structure

```text
sujian-novel/
├── .env.example                # Production Docker Compose environment template
├── .gitignore                  # Excludes local DB, uploads, .venv, node_modules, secrets
├── .github/workflows/ci.yml    # GitHub Actions backend syntax & Nuxt build checks
├── Caddyfile                   # Production gateway (HTTPS, security headers, caching, proxy)
├── LICENSE                     # MIT License
├── docker-compose.yml          # One-command stack (PostgreSQL + FastAPI + Nuxt + Caddy)
├── start-dev.ps1               # Windows local dev launcher
├── README.md                   # English README
├── README.zh-CN.md             # Simplified Chinese README
├── docs/
│   ├── TECHNICAL_DESIGN.en.md  # This document
│   └── TECHNICAL_DESIGN.md     # Chinese technical documentation
├── backend/
│   ├── Dockerfile              # Python 3.12-slim production image
│   ├── pyproject.toml          # Dependencies (including [postgres] extra)
│   ├── .env.example            # Backend environment template
│   └── app/
│       ├── main.py             # FastAPI app, Lifespan, auto column migration, security & CSRF middleware
│       ├── core/
│       │   ├── config.py       # Pydantic Settings & process start timestamp
│       │   ├── security.py     # JWT, Cookies, Argon2id & WordPress password verification
│       │   ├── deps.py         # Current-user resolution & RBAC role dependencies
│       │   ├── rate_limit.py   # Bounded in-memory sliding-window limiter & trusted-proxy IP parser
│       │   ├── sanitizer.py    # nh3 HTML sanitization, word count, excerpt extraction & safe URL validator
│       │   └── cache_hook.py   # Nuxt cache revalidation webhook
│       ├── db/
│       │   ├── base.py         # SQLAlchemy Base, cross-DB IDType / JSONType / UTCDateTime
│       │   └── session.py      # Async engine (SQLite WAL & PostgreSQL pooling)
│       ├── models/             # ORM models (user / taxonomy / work / community / enums)
│       ├── schemas/            # Pydantic request & response schemas (auth / work / community)
│       ├── services/
│       │   ├── seed.py         # Idempotent first-run seed data initializer
│       │   ├── work_helpers.py # Batch card assembly (no N+1), site settings loader, collection stats
│       │   ├── storage.py      # Qiniu Kodo signed upload, local dual-write, YYYY/MM/DD naming, probe & sync
│       │   ├── backup.py       # Optional site backup & scheduler (SQLite/PG + uploads .tar.gz, local/Qiniu, retention pruning)
│       │   ├── anti_abuse.py   # Anti-spam registration/comment engine, SVG math captcha, Turnstile, IP & email rules
│       │   ├── quote_client.py # Multi-source Hitokoto/poetry async speed tester, SSRF guard, hourly cache
│       │   ├── email.py        # Async SMTP mailer (OTP, pending review alerts, approval notices)
│       │   └── audit.py        # Admin/editor audit log writer
│       └── api/v1/
│           ├── router.py       # Aggregates 6 API routers under /api/v1
│           ├── public.py       # Public feed, home, sitemap data, view/like, public comments
│           ├── auth.py         # OTP, register, login, refresh, logout, password reset, profile
│           ├── studio.py       # Creator single/collection/chapter drafts, submit, cover upload, review history
│           ├── community.py    # Comments/replies creation & deletion, cloud bookmarks & progress
│           ├── editor.py       # Review queue count/list/diff/decision, featured toggle, comment moderation
│           └── admin.py        # Site overview diagnostics, user management, paginated works, taxonomy, settings, storage, logs
└── frontend/
    ├── Dockerfile              # Multi-stage Node 22-alpine build
    ├── nuxt.config.ts          # Nuxt configuration & SSR/SPA route rules
    ├── tailwind.config.ts      # Warm paper theme palette & typography tokens
    ├── tsconfig.json           # TypeScript config
    ├── app.vue                 # Root shell (initial session/config fetch, dynamic favicon)
    ├── types/index.ts          # Shared TypeScript interfaces
    ├── composables/            # useApi / useAuth / useSiteConfig / useMediaUrl / usePageSeo / useReaderSettings / useFormat / usePendingReviewCount / useToast
    ├── middleware/             # auth.ts / editor.ts / admin.ts route guards
    ├── layouts/                # default.vue (public) / reader.vue (reader) / dashboard.vue (studio & admin)
    ├── components/             # WorkCard / SmartImg / SiteLogo / SiteChronicleWidget / CommentSection / NumberPagination / editor/* / reader/*
    ├── pages/                  # index / singles / collections / author / auth / studio / admin
    └── server/
        ├── middleware/security-headers.ts  # Nitro security headers & private-route noindex
        ├── api/_internal/revalidate.post.ts
        └── routes/
            ├── robots.txt.ts               # Dynamic robots.txt
            ├── sitemap.xml.ts              # Dynamic XML Sitemap
            ├── api/v1/[...path].ts         # Dev API proxy
            └── uploads/[...path].ts        # Upload proxy with path-traversal protection
```

---

## 4. Database Design

### 4.1 Cross-Database Compatibility ([base.py](../backend/app/db/base.py), [session.py](../backend/app/db/session.py))
- **`IDType`**: `BIGINT` on PostgreSQL, `INTEGER` on SQLite (ensuring `AUTOINCREMENT` compatibility).
- **`JSONType`**: `JSONB` on PostgreSQL, `JSON` on SQLite.
- **`UTCDateTime`**: Normalizes timestamps to UTC on write and re-attaches `timezone.utc` on read, preventing SQLite timezone-stripping bugs.
- **SQLite WAL Mode**: Automatically executes `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON`.
- **Idempotent Auto Column Migration** ([main.py](../backend/app/main.py) `_ensure_schema_columns`): Safely adds newly introduced columns on startup for existing databases (e.g., `works.like_count`, `work_contents.draft_cover_url`, `work_contents.draft_tag_names`, `comments.reply_to_user_id`).

### 4.2 Core Tables (14 Tables)

| Domain | Table | Key Columns & Indexes | Purpose |
| :--- | :--- | :--- | :--- |
| **Users & Auth** | `users` | `email(unique)`, `password_hash`, `nickname`, `role`, `is_active`, `avatar_url`, `bio` | Accounts, RBAC roles, and profile metadata |
| | `email_verification_codes` | `email`, `purpose`, `code_hash`, `ip_address`, `expires_at`, `used_at` | 6-digit OTP hashes for registration & reset (10-min TTL) |
| | `refresh_tokens` | `user_id`, `token_hash(unique)`, `user_agent`, `ip_address`, `expires_at`, `revoked_at` | 14-day revocable refresh tokens with rotation |
| **Taxonomy** | `categories` | `name`, `slug(unique)`, `scope(single/collection/both)`, `sort_order`, `is_active` | Admin-defined categories |
| | `tags` | `name(unique)`, `slug(unique)`, `is_featured`, `usage_count`, `created_by` | Preset & author-defined tags with merge support |
| | `work_tags` | Composite PK `(work_id, tag_id)` | Many-to-many work/tag links (up to 8 tags per work) |
| **Works & Chapters** | `works` | `work_type(single/collection)`, `author_id`, `category_id`, `title`, `summary`, `cover_url`, `status`, `serial_status`, `word_count`, `view_count`, `like_count`, `is_featured`, `published_at`, `last_chapter_at` | Main table for singles & collections (`ix_works_public_feed`, `ix_works_author_status`) |
| | `work_contents` | `work_id(PK)`, `content_html`, `draft_title`, `draft_summary`, `draft_cover_url`, `draft_tag_names`, `draft_content_html`, `has_pending_revision` | Single body & drafts; also isolates pending revisions for published works |
| | `chapters` | `work_id`, `title`, `sort_order`, `word_count`, `status`, `published_at` | Chapter metadata & ordering within collections |
| | `chapter_contents` | `chapter_id(PK)`, `content_html`, `draft_title`, `draft_content_html`, `has_pending_revision` | Chapter HTML body & isolated pending revision drafts |
| **Community & Moderation** | `comments` | `work_id`, `chapter_id`, `user_id`, `parent_id`, `reply_to_user_id`, `content`, `status` | Comments & 2-level nested replies preserving `@reply_to_user` |
| | `bookmarks` | Composite PK `(user_id, work_id)`, `last_chapter_id`, `scroll_ratio` | Cloud bookshelf & reading progress sync |
| | `work_likes` | Composite PK `(user_id, work_id)` | Per-user deduplicated like tracking |
| | `review_records` | `target_type`, `target_id`, `author_id`, `reviewer_id`, `action`, `reason` | Editorial approve / reject / unpublish history |
| **Config & Audit** | `site_settings` | `key(PK)`, `value(JSON)`, `updated_by` | Centralized settings store (5 independent keys) |
| | `audit_logs` | `actor_id`, `action`, `target_type`, `target_id`, `detail(JSON)`, `ip_address` | Sensitive admin & editor audit trail |

### 4.3 `site_settings` Namespaces
All admin settings updates via `PUT /api/v1/admin/settings` merge **incrementally per key**, split cleanly into 5 namespaces:
1. `site_info`: Site title, canonical `site_url`, SEO keywords, homepage hero title/eyebrow, description, announcement, footer, ICP filing, custom single/collection labels & channel descriptions, page size, summary max length, text/image logo, launch date, quote refresh interval, external quote API pool, and preset quotes.
2. `features`: Registration toggle, comments toggle, custom tags toggle, homepage Site Chronicle widget toggle, and **published-work revision review switches** (`review_published_body_edit`, `review_published_meta_edit`).
3. `smtp`: SMTP host, port, SSL/TLS, username, password (redacted as `password_set: true` on read).
4. `review_notifications`: Pending-review email alert toggle, recipient scopes (manual super-admin email / all editors / selected editors & super admins), and approval notification email toggle for authors.
5. `storage`: Qiniu Cloud Kodo toggle, AK, SK (redacted as `qiniu_secret_key_set: true` on read), Bucket, Region, custom upload endpoint, CDN domain, key prefix, and image style suffix.
6. `security`: Human verification mode (`none / math / turnstile`), trigger scenes, Cloudflare Turnstile keys (redacted as `turnstile_secret_key_set: true`), disposable email blocker, email domain blacklist/whitelist, per-IP daily signup cap, comment blocked keywords, external URL & duplicate blocking, new-account cooldown, comment rate limit, emergency pre-moderation toggle, and IP/CIDR blocklist.

---

## 5. RBAC Permissions & Content Review Workflow

### 5.1 5-Role Permission Matrix

| Capability | Guest | Author (`author`) | Featured Author (`featured_author`) | Editor (`editor`) | Super Admin (`super_admin`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Browse public works, local reader prefs, guest likes | ✅ | ✅ | ✅ | ✅ | ✅ |
| Post comments & nested replies, cloud bookshelf | — | ✅ | ✅ | ✅ | ✅ |
| Author singles/collections/chapters, drafts & preview | — | ✅ | ✅ | ✅ | ✅ |
| Publish & update without moderation (direct publish) | — | — | ✅ | ✅ | ✅ |
| Review queue, approve/reject/unpublish, feature, delete comments | — | — | — | ✅ | ✅ |
| Site overview, user roles, taxonomy, settings, cloud storage, audit logs | — | — | — | — | ✅ |

### 5.2 Submission Validation & Revision State Machine

```mermaid
stateDiagram-v2
    [*] --> draft: Create draft (save freely with any fields)
    draft --> pending_review: Standard author submits (mandatory fields validated)
    draft --> published: Featured / Editor / Admin submits (instant publish)
    pending_review --> published: Editor approves (optional email to author)
    pending_review --> rejected: Editor rejects with feedback
    rejected --> pending_review: Author revises and resubmits
    published --> published: Category or serial-status update (always instant)
    published --> pending_revision: Standard author edits body/meta (governed by admin toggles)
    pending_revision --> published: Editor approves (atomically replaces live version)
    pending_revision --> published: Editor rejects revision (live version stays intact)
    published --> unpublished: Editor / Admin unpublishes work
```

- **Draft vs. Submission Rules**:
  - Saving drafts (manual or 20s autosave) **never blocks** on incomplete fields.
  - **Single submission**: requires `category`, `cover image`, and `body`; `summary` is optional (homepage cards automatically fall back to `extract_excerpt` from the body).
  - **Collection submission**: requires `category`, `cover image`, and `summary` (bounded by `summary_max_length`).
- **Editing Published Works (Standard Authors)**:
  - **Always instant (no review)**: changing category on a single, or changing category / serialization status on a collection.
  - **Admin-configurable toggles** (`/admin/appearance`):
    - `review_published_body_edit`: whether editing title/body of published singles or chapters enters the revision queue.
    - `review_published_meta_edit`: whether editing cover, summary, tags, or collection title enters the revision queue.
  - Pending revisions are isolated in `draft_*` columns so public readers always see the approved live version until an editor approves the update.

---

## 6. Authentication & WordPress Password Compatibility

### 6.1 Dual-Cookie Token Rotation ([security.py](../backend/app/core/security.py), [auth.py](../backend/app/api/v1/auth.py))
- **Access Token**: Short-lived JWT (`HS256`, default 60 min) stored in an `HttpOnly; SameSite=Lax; Path=/` cookie (`sujian_access`).
- **Refresh Token**: 48-byte cryptographically random token stored only as a salted SHA-256 hash in `refresh_tokens`, sent in an `HttpOnly; SameSite=Lax; Path=/api/v1/auth` cookie (`sujian_refresh`, 14-day TTL).
- **Rotation & Silent Retry**: `POST /api/v1/auth/refresh` revokes the old refresh token and issues a fresh pair; frontend [useApi.ts](../frontend/composables/useApi.ts) performs single-flight silent refresh and retries `401` responses transparently.

### 6.2 Seamless Legacy WordPress Hash Support
To migrate users from existing WordPress sites without forcing password resets, `verify_password` in [security.py](../backend/app/core/security.py) natively recognizes:
- **Native**: `Argon2id` (`pwdlib`).
- **WordPress 2.5–6.7**: Pure-Python `phpass` (`$P$` / `$H$` iterated MD5 with `ITOA64` encoding).
- **WordPress 6.8+**: `$wp$2y$` (HMAC-SHA384 with key `wp-sha384` + Base64 pre-hash followed by bcrypt).
- **Standard bcrypt**: `$2y$` / `$2b$` / `$2a$`.
- **Transparent Upgrade**: Upon a user's first successful sign-in, `POST /auth/login` atomically re-hashes and saves `user.password_hash` as native Argon2id in the same transaction.

---

## 7. Dual-Write Image Storage & Failover (Qiniu Kodo + Local)

### 7.1 Directory Structure & Naming ([storage.py](../backend/app/services/storage.py))
- Uploaded images (covers resized up to `960px` WebP 84%, site logos `256×256` RGBA WebP 92%) are re-encoded via Pillow with EXIF metadata stripped.
- Files are bucketed by date (`YYYY/MM/DD`, UTC+8) and renamed uniformly to **`YYYYMMDD<6-lowercase-letters>.webp`**:
  - Local path: `backend/uploads/covers/2026/12/21/20261221asdfgh.webp`
  - Stored DB path: `/uploads/covers/2026/12/21/20261221asdfgh.webp`
  - Qiniu object key: `{prefix}covers/2026/12/21/20261221asdfgh.webp`

### 7.2 Three-Layer Failover
1. **Local-First Dual Write**: `save_image_dual` always persists to local disk first, then computes a native HMAC-SHA1 Qiniu Kodo Upload Token and mirrors the file asynchronously via `httpx` (`z0`, `cn-east-2`, `z1`, `z2`, `na0`, `as0`, or `custom`). Cloud hiccups never fail an author's upload.
2. **Dynamic URL Resolution & Instant Fallback** ([useMediaUrl.ts](../frontend/composables/useMediaUrl.ts), [SmartImg.vue](../frontend/components/SmartImg.vue)):
   - Because the DB stores canonical relative paths (`/uploads/...`), switching CDN domains or disabling Qiniu takes effect across the entire site immediately with zero DB migration.
   - `<SmartImg>` catches image `error` events and immediately falls back to local `/uploads/...`; after 3 consecutive CDN failures, a **5-minute client-side circuit breaker** routes subsequent images straight to local storage.
3. **Admin Operations** (`/admin/storage`): End-to-end Qiniu probe (real upload + CDN readback latency check) and one-click recursive sync of all historical local images.

---

## 8. Full-Site SEO & Site Chronicle Widget

### 8.1 SEO Pipeline
- **Dynamic Crawl Endpoints**:
  - [sitemap.xml.ts](../frontend/server/routes/sitemap.xml.ts): Queries `/api/v1/public/sitemap-data` and builds a live XML Sitemap covering home, channels, all published singles, collections, published chapters, and author profiles (10-min cache).
  - [robots.txt.ts](../frontend/server/routes/robots.txt.ts): Allows public pages, disallows `/admin`, `/studio`, `/auth`, `/api/`, and advertises the absolute `Sitemap` URL.
  - [security-headers.ts](../frontend/server/middleware/security-headers.ts): Injects `X-Robots-Tag: noindex, nofollow, noarchive` on private/admin/auth routes.
- **Structured Metadata** ([usePageSeo.ts](../frontend/composables/usePageSeo.ts)):
  - Injects `canonical`, Open Graph (`og:*`), Twitter Cards, and Schema.org JSON-LD (`WebSite` + `SearchAction`, `CollectionPage`, `Article`, `Book`, `Chapter`, `Person`); search result pages are automatically marked `noindex`.

### 8.2 Site Chronicle & Quote Pool
- **Responsive Layout** ([SiteChronicleWidget.vue](../frontend/components/SiteChronicleWidget.vue)): 3-column Bento grid on desktop (daily quote card + 6 standalone metric tiles + coral/amber/mint 3-ring gradient clock); compacted 2-column layout on mobile with clock hidden.
- **Multi-Source Quote Engine** ([quote_client.py](../backend/app/services/quote_client.py)): Supports multiple Hitokoto / Jinrishici JSON or plain-text endpoints with drag/button priority sorting, non-blocking async DNS SSRF validation, concurrent latency testing, configurable hourly cache, tap-to-refresh, and preset fallback quotes.

---

## 9. Defense-in-Depth Security Checklist

| Layer | Implementation | Controls |
| :--- | :--- | :--- |
| **Anti-Abuse & Anti-Spam** | [anti_abuse.py](../backend/app/services/anti_abuse.py), [HumanVerify.vue](../frontend/components/HumanVerify.vue), [security.vue](../frontend/pages/admin/security.vue) | Stateless HMAC SVG math captcha (single-use anti-replay) + optional Cloudflare Turnstile, hidden honeypot, 100+ disposable email blocker, domain allow/blocklist, daily per-IP signup cap, keyword/URL/duplicate/cooldown comment filters, IP/CIDR blocklist, and emergency comment pre-moderation queue |
| **Rate Limiting & Brute-Force Guard** | [rate_limit.py](../backend/app/core/rate_limit.py), [auth.py](../backend/app/api/v1/auth.py), [community.py](../backend/app/api/v1/community.py), [public.py](../backend/app/api/v1/public.py) | Login (15/5m per IP + 6-failure account lockout for 10m + constant-time anti-enumeration check), OTP verify (8/10m), register (8/h), password reset (10/10m), comments (6/m per user), likes (30/m per IP), views (80/m per IP), uploads (25/5m per user); `X-Forwarded-For` trusted only from loopback/private proxy IPs |
| **CSRF Defense** | [main.py](../backend/app/main.py) | `SameSite=Lax` cookies + strict `Origin`/`Referer` check on all state-changing methods (`POST`, `PUT`, `PATCH`, `DELETE`) |
| **XSS & URL Injection** | [sanitizer.py](../backend/app/core/sanitizer.py) | Rust `nh3` strict tag/attribute allowlist on rich text with `noopener noreferrer nofollow` on external links; `sanitize_safe_url` blocks `javascript:` and `data:` schemes |
| **SSRF & Path Traversal** | [quote_client.py](../backend/app/services/quote_client.py), [storage.py](../backend/app/services/storage.py), [uploads/[...path].ts](../frontend/server/routes/uploads/%5B...path%5D.ts) | Resolves external quote/CDN hosts and blocks private/loopback/reserved IPs; upload proxy rejects `..`, `\`, and null bytes |
| **Body & Upload Hardening** | [main.py](../backend/app/main.py), [studio.py](../backend/app/api/v1/studio.py) | Hard 8 MB request body cap (`413`); Pillow image decode/re-encode strips EXIF and neutralizes polyglot payloads |
| **3-Layer Security Headers** | [main.py](../backend/app/main.py), [security-headers.ts](../frontend/server/middleware/security-headers.ts), [Caddyfile](../Caddyfile) | `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `X-Permitted-Cross-Domain-Policies`, production HSTS, and `Cache-Control: no-store, private` on auth/admin APIs |

---

## 10. REST API Reference

Base prefix: `/api/v1` (plus backend `GET /health` and Nitro `/robots.txt`, `/sitemap.xml`).

### 10.1 Public (`/public`)
| Endpoint | Description |
| :--- | :--- |
| `GET /public/site` | Non-sensitive `site_info`, `features`, and public `storage` CDN routing config |
| `GET /public/home` | Aggregated homepage data (featured, latest singles/collections, taxonomy, library stats) |
| `GET /public/works` | Paginated public works (`work_type`, `category`, `tag`, `q`, `sort=latest/popular`, `page`, `page_size`) |
| `GET /public/works/{work_id}` | Single or collection detail (chapters TOC, bookmark & like state) |
| `GET /public/collections/{work_id}/chapters/{chapter_id}` | Chapter content with prev/next chapter navigation |
| `POST /public/works/{work_id}/view` | Increment view counter (IP rate-limited) |
| `POST /public/works/{work_id}/like` | Toggle like (DB composite key for signed-in users; client state + IP limit for guests) |
| `GET /public/taxonomy` | Active public categories & tags |
| `GET /public/authors/{author_id}` | Author public profile & published works |
| `GET /public/comments` | Visible comments & 2-level reply threads for a work/chapter |
| `GET /public/quote` | Daily chronicle quote (hourly cached; supports `force=true`) |
| `GET /public/captcha` | Generate single-use HMAC-signed SVG arithmetic captcha (IP rate-limited) |
| `GET /public/sitemap-data` | Lightweight public URL dataset for dynamic `sitemap.xml` |

### 10.2 Authentication & Profile (`/auth`)
| Endpoint | Description |
| :--- | :--- |
| `POST /auth/send-code` | Send 6-digit registration/reset email OTP (60s/email + 15/h per IP) |
| `POST /auth/register` | Register via email OTP (grants `author` role) |
| `POST /auth/login` | Authenticate & issue dual HttpOnly cookies (supports WP hash upgrade + lockout) |
| `POST /auth/refresh` | Rotate refresh token and issue fresh token pair |
| `POST /auth/logout` | Revoke active refresh token and clear cookies |
| `POST /auth/reset-password` | Reset password with OTP and revoke all existing sessions |
| `GET /auth/session` | Silent session probe (returns HTTP 200 for both guests and signed-in users) |
| `GET /auth/me` · `PATCH /auth/me` · `POST /auth/me/avatar` | Personal Center: read/update nickname & bio, upload `256×256` WebP avatar (Qiniu + local dual-write) |
| `POST /auth/change-password` | Change password with current password check, revoking all other devices while keeping current session |
| `POST /auth/change-email/send-code` · `POST /auth/change-email/confirm` | Verify current password + 6-digit OTP to new email for secure email rebinding |
| `GET /auth/sessions` · `POST /auth/sessions/revoke-others` | List active device sessions / sign out all other devices in one click |

### 10.3 Creator Studio (`/studio`, Authenticated)
- `GET /studio/works` · `POST /studio/works`: List my works / create single or collection draft
- `GET /studio/works/{id}` · `DELETE /studio/works/{id}`: Fetch draft & live state / permanently delete work
- `PATCH /studio/works/{id}`: Update work metadata (category/serial status instant; other edits follow revision policy)
- `PUT /studio/works/{id}/draft`: Save single draft (autosave-safe; category update takes effect immediately)
- `POST /studio/works/{id}/submit`: Submit for publication or editorial review (enforces mandatory fields)
- `POST /studio/works/{id}/chapters` · `PATCH /studio/works/{id}/chapters/reorder`: Create chapter draft / reorder chapters
- `GET/PUT/POST/DELETE /studio/chapters/{id}` (`/draft`, `/submit`): Read, save, submit, or delete chapters
- `GET /studio/tags` · `POST /studio/tags`: Search and create custom tags
- `POST /studio/uploads/cover`: Upload cover image (WebP + `YYYY/MM/DD` + Qiniu/local dual write)
- `GET /studio/reviews`: View author's editorial review history

### 10.4 Community & Bookshelf (Authenticated)
- `POST /comments` · `DELETE /comments/{id}`: Post top-level comment or nested reply (protected by anti-spam rules & optional pre-moderation); commenter, work author, or editor/admin may delete, and deleting a top-level comment cascades soft-delete to all child replies
- `GET /bookmarks` · `PUT /bookmarks/{work_id}` · `DELETE /bookmarks/{work_id}`: Cloud bookshelf & reading progress sync

### 10.5 Editorial Review (`/editor`, `editor` or `super_admin`)
- `GET /editor/queue/count`: Live pending review count for badges
- `GET /editor/queue` · `GET /editor/queue/{target_type}/{target_id}`: Pending queue & live-vs-draft comparison payload
- `POST /editor/review`: Approve (optional email to author), reject with reason, or unpublish
- `PATCH /editor/works/{id}/feature` · `DELETE /editor/comments/{id}`: Feature curation & comment moderation

### 10.6 Super Admin (`/admin`, `super_admin` only)
- `GET /admin/overview` · `GET /admin/stats`: Dashboard KPIs, site SEO score, cloud storage status, DB latency, disk usage, 6-point security audit
- `GET /admin/works` · `PATCH /admin/works/{id}/metrics`: Server-paginated site works (6/page default) & manual view/like adjustments
- `GET /admin/users` · `PATCH /admin/users/{id}/role` · `PATCH /admin/users/{id}/status`: User search, role changes, account enable/disable
- `GET/POST/PATCH/DELETE /admin/categories` · `GET/POST/PATCH/DELETE /admin/tags` · `POST /admin/tags/merge`: Full taxonomy management & tag merging
- `GET /admin/settings` · `PUT /admin/settings`: Read and incrementally update partitioned site settings
- `POST /admin/settings/test-review-email` · `POST /admin/uploads/logo` · `POST /admin/quotes/test`: Test review alert email, upload site logo, benchmark quote endpoints
- `POST /admin/storage/test-qiniu` · `POST /admin/storage/sync-qiniu`: Probe Qiniu upload + CDN readback & batch sync historical local images
- `GET/PUT /admin/backups(/config)` · `POST /admin/backups/run` · `GET /admin/backups/{filename}/download` · `DELETE /admin/backups/{filename}`: Optional local/Qiniu scheduled & manual full-site `.tar.gz` backups with automatic retention pruning
- `GET /admin/comments/pending` · `POST /admin/comments/{id}/moderate`: Inspect pending comments and approve or reject in one click
- `GET /admin/audit-logs` · `PUT /admin/audit-logs/retention` · `POST /admin/audit-logs/cleanup`: Server-paginated/searchable audit logs, configurable retention policy (permanent by default), and manual history cleanup

---

## 11. Environment Variables & Production Operations

### 11.1 Key Backend Environment Variables

| Variable | Dev Default | Production Recommendation |
| :--- | :--- | :--- |
| `ENV` / `DEBUG` | `development` / `true` | Set `production` / `false` (disables `/docs`) |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/novel.db` | Switch to `postgresql+asyncpg://user:pass@host:5432/novel_db` |
| `JWT_SECRET_KEY` | Local placeholder | **Required**: >=64-char random secret (`openssl rand -hex 32`) |
| `COOKIE_SECURE` | `false` | Set `true` behind HTTPS (also enables HSTS) |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Set to exact production origin, e.g. `https://your-domain.com` |
| `EMAIL_DEV_MODE` | `true` | Set `false` and configure SMTP in **Admin → Email & Notifications** |
| `DEFAULT_ADMIN_EMAIL` / `PASSWORD` | `admin@sujian.com` / `Admin123456!` | Set a strong password before first boot (or reset immediately) |
| `UPLOAD_DIR` / `MAX_COVER_SIZE_MB` | `./uploads` / `5` | Mount a persistent Docker volume at `/app/uploads` |

### 11.2 Sizing & Deployment Topologies
- **Recommended Starting Spec**: **2 vCPU / 4 GB RAM / 40 GB+ SSD** (plus 2 GB swap to absorb Nuxt build spikes). Paired with Qiniu CDN, a single node comfortably serves tens of thousands of daily reads.
- **Option A · Docker Compose + Caddy (Bare VPS)**:
  - Populate root `.env` from [`.env.example`](../.env.example), then run `docker compose up -d --build`. Caddy handles automatic TLS certificates and static `/uploads/` serving.
- **Option B · 1Panel / Nginx Panel + Docker**:
  - Run `postgres`, `backend`, and `frontend` bound to `127.0.0.1:8000` and `127.0.0.1:3000`; terminate HTTPS in 1Panel OpenResty and proxy `/api/v1/*`, `/uploads/*`, and `/`. Schedule daily `pg_dump` and `uploads/` backups to off-site object storage.
- **Horizontal Scaling (Multi-Node Load Balancing)**:
  - Point multiple stateless `backend` + `frontend` nodes to a managed HA PostgreSQL database in the same VPC region, share the same `JWT_SECRET_KEY`, place a load balancer (SLB/CLB/Cloudflare) in front with health checks on `GET /health`, and enable Qiniu CDN so image assets stay consistent across nodes.
