type ApiRequestOptions = Parameters<typeof $fetch>[1]

export function extractErrorMessage(err: any, fallback = '请求失败，请稍后重试'): string {
  const detail = err?.data?.detail || err?.response?._data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  if (typeof err?.message === 'string' && !err.message.includes('fetch')) return err.message
  return fallback
}

export function useApi() {
  let refreshing: Promise<boolean> | null = null

  async function tryRefresh(): Promise<boolean> {
    if (!refreshing) {
      refreshing = $fetch('/api/v1/auth/refresh', {
        method: 'POST',
        credentials: 'include',
      })
        .then(() => true)
        .catch(() => false)
        .finally(() => {
          refreshing = null
        })
    }
    return refreshing
  }

  async function request<T>(path: string, options: ApiRequestOptions = {}, retry = true): Promise<T> {
    const url = path.startsWith('/api/') ? path : `/api/v1${path.startsWith('/') ? path : `/${path}`}`
    try {
      return (await $fetch<T>(url, {
        credentials: 'include',
        ...(options || {}),
      })) as T
    } catch (err: any) {
      const status = err?.response?.status || err?.statusCode
      if (
        import.meta.client &&
        status === 401 &&
        retry &&
        !url.includes('/auth/login') &&
        !url.includes('/auth/refresh')
      ) {
        const ok = await tryRefresh()
        if (ok) {
          return request<T>(path, options, false)
        }
      }
      throw err
    }
  }

  return { request, extractErrorMessage }
}
