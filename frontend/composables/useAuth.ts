import type { UserMe, UserRole } from '~/types'

export const ROLE_LABELS: Record<UserRole, { label: string; color: string; desc: string }> = {
  author: {
    label: '作者',
    color: 'bg-stone-100 text-stone-700 border-stone-200',
    desc: '可评论、存草稿与投稿，发布需经编辑审核',
  },
  featured_author: {
    label: '特约作者',
    color: 'bg-amber-50 text-amber-800 border-amber-200',
    desc: '发布单篇与章节免审核直接上线',
  },
  editor: {
    label: '编辑',
    color: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    desc: '可审核作者稿件、管理推荐位与评论',
  },
  super_admin: {
    label: '超级管理员',
    color: 'bg-orange-50 text-orange-800 border-orange-200',
    desc: '拥有全站用户、分类、标签与系统管理权限',
  },
}

export function useAuth() {
  const user = useState<UserMe | null>('auth_user', () => null)
  const initialized = useState<boolean>('auth_initialized', () => false)
  const { request } = useApi()

  const isLoggedIn = computed(() => Boolean(user.value))
  const isExemptFromReview = computed(() =>
    Boolean(user.value && ['featured_author', 'editor', 'super_admin'].includes(user.value.role)),
  )
  const isEditor = computed(() =>
    Boolean(user.value && ['editor', 'super_admin'].includes(user.value.role)),
  )
  const isSuperAdmin = computed(() => user.value?.role === 'super_admin')

  async function fetchMe(force = false): Promise<UserMe | null> {
    if (initialized.value && !force) return user.value
    if (import.meta.server) {
      const headers = useRequestHeaders(['cookie'])
      const rawCookie = headers.cookie || ''
      if (!rawCookie.includes('sujian_access=')) {
        user.value = null
        initialized.value = true
        return null
      }
      try {
        const res = await request<{ authenticated: boolean; user: UserMe | null }>('/auth/session', { headers }, false)
        user.value = res.user
      } catch {
        user.value = null
      } finally {
        initialized.value = true
      }
      return user.value
    }
    try {
      const res = await request<{ authenticated: boolean; user: UserMe | null }>('/auth/session', {}, false)
      user.value = res.user
    } catch {
      user.value = null
    } finally {
      initialized.value = true
    }
    return user.value
  }

  async function login(email: string, password: string) {
    const res = await request<{ user: UserMe }>('/auth/login', {
      method: 'POST',
      body: { email, password },
    })
    user.value = res.user
    initialized.value = true
    return res.user
  }

  async function register(payload: {
    email: string
    code: string
    password: string
    nickname: string
    website?: string
  }) {
    const res = await request<{ user: UserMe }>('/auth/register', {
      method: 'POST',
      body: payload,
    })
    user.value = res.user
    initialized.value = true
    return res.user
  }

  async function logout() {
    try {
      await request('/auth/logout', { method: 'POST' })
    } finally {
      user.value = null
      initialized.value = true
    }
  }

  return {
    user,
    initialized,
    isLoggedIn,
    isExemptFromReview,
    isEditor,
    isSuperAdmin,
    fetchMe,
    login,
    register,
    logout,
    roleMeta: (role?: UserRole | null) => (role ? ROLE_LABELS[role] : null),
  }
}
