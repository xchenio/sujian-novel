export type UserRole = 'author' | 'featured_author' | 'editor' | 'super_admin'
export type WorkType = 'single' | 'collection'
export type WorkStatus = 'draft' | 'pending_review' | 'published' | 'rejected' | 'unpublished'
export type SerialStatus = 'ongoing' | 'completed'
export type CategoryScope = 'collection' | 'single' | 'both'

export interface UserBrief {
  id: number
  nickname: string
  avatar_url?: string | null
  bio?: string | null
  role: UserRole
}

export interface UserMe extends UserBrief {
  email: string
  is_active: boolean
  email_verified_at?: string | null
  created_at: string
}

export interface Category {
  id: number
  name: string
  slug: string
  scope: CategoryScope
  description?: string | null
  sort_order: number
  is_active: boolean
}

export interface Tag {
  id: number
  name: string
  slug: string
  is_featured: boolean
  usage_count: number
}

export interface WorkCard {
  id: number
  work_type: WorkType
  title: string
  summary?: string | null
  excerpt?: string | null
  cover_url?: string | null
  status: WorkStatus
  serial_status?: SerialStatus | null
  word_count: number
  view_count: number
  like_count: number
  comment_count?: number
  is_featured: boolean
  featured_order: number
  published_at?: string | null
  last_chapter_at?: string | null
  created_at: string
  updated_at: string
  author: UserBrief
  category?: Category | null
  tags: Tag[]
  chapter_count: number
  latest_chapter_id?: number | null
  latest_chapter_title?: string | null
  has_pending_revision: boolean
}

export interface ChapterSummary {
  id: number
  work_id: number
  title: string
  sort_order: number
  word_count: number
  status: WorkStatus
  published_at?: string | null
  updated_at: string
  has_pending_revision: boolean
}

export interface WorkDetailPublic extends WorkCard {
  content_html?: string | null
  chapters: ChapterSummary[]
  bookmarked: boolean
  liked: boolean
  last_chapter_id?: number | null
}

export interface ChapterRead {
  id: number
  work_id: number
  work_title: string
  author: UserBrief
  title: string
  sort_order: number
  word_count: number
  content_html: string
  published_at?: string | null
  prev_chapter?: ChapterSummary | null
  next_chapter?: ChapterSummary | null
}

export interface StudioWorkDetail extends WorkCard {
  content_html: string
  draft_title?: string | null
  draft_summary?: string | null
  draft_cover_url?: string | null
  draft_tag_names?: string[] | null
  draft_content_html: string
  chapters: ChapterSummary[]
  notice?: string | null
}

export interface StudioChapterDetail extends ChapterSummary {
  content_html: string
  draft_title?: string | null
  draft_content_html: string
}

export interface CommentItem {
  id: number
  work_id: number
  chapter_id?: number | null
  parent_id?: number | null
  content: string
  created_at: string
  user: UserBrief
  reply_to_user?: UserBrief | null
  replies: CommentItem[]
}

export interface BookmarkItem {
  work_id: number
  last_chapter_id?: number | null
  scroll_ratio: number
  updated_at: string
  work: WorkCard
}

export interface ReviewQueueItem {
  target_type: 'work' | 'chapter'
  target_id: number
  work_id: number
  work_type: WorkType
  title: string
  parent_work_title?: string | null
  summary?: string | null
  cover_url?: string | null
  word_count: number
  is_revision: boolean
  author: UserBrief
  submitted_at: string
}

export interface ReviewDetail extends ReviewQueueItem {
  draft_content_html: string
  published_content_html?: string | null
  category?: Category | null
  tags: Tag[]
}

export interface ReviewRecord {
  id: number
  target_type: string
  target_id: number
  target_title: string
  action: string
  reason?: string | null
  reviewer?: UserBrief | null
  created_at: string
}

export interface PublicSiteStats {
  users_total: number
  works_total: number
  singles_total: number
  collections_total: number
  total_words: number
  views_total: number
  likes_total: number
  comments_total: number
  weekly_published: number
}

export interface HomeData {
  site_info: {
    site_name: string
    site_url?: string
    seo_keywords?: string
    hero_eyebrow?: string
    hero_title?: string
    tagline: string
    description: string
    announcement: string
    footer_text: string
    icp_number?: string
    public_security_number?: string
    single_label?: string
    collection_label?: string
    single_description?: string
    collection_description?: string
    launch_date?: string
    chronicle_quote?: string
    enable_hitokoto?: boolean
    quote_refresh_hours?: number
    chronicle_presets?: string[]
    home_page_size?: number
    summary_max_length?: number
    logo_type?: 'text' | 'image'
    logo_text?: string
    logo_image_url?: string
    favicon_url?: string
  }
  features: {
    allow_registration: boolean
    allow_comments: boolean
    allow_custom_tags: boolean
    show_home_chronicle?: boolean
    review_published_body_edit?: boolean
    review_published_meta_edit?: boolean
  }
  site_stats: PublicSiteStats
  featured_works: WorkCard[]
  latest_singles: WorkCard[]
  latest_collections: WorkCard[]
  categories: Category[]
  featured_tags: Tag[]
}

export interface AdminUser extends UserMe {
  work_count: number
}

export interface AuditLogItem {
  id: number
  action: string
  target_type: string
  target_id?: number | null
  detail?: Record<string, any> | null
  ip_address?: string | null
  actor?: UserBrief | null
  created_at: string
}
