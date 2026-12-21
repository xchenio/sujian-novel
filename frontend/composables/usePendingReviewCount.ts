export function usePendingReviewCount() {
  const pendingCount = useState<number>('editor_pending_review_count', () => 0)
  const { isEditor } = useAuth()
  const { request } = useApi()

  async function refreshPendingCount(): Promise<number> {
    if (!import.meta.client || !isEditor.value) {
      pendingCount.value = 0
      return 0
    }
    try {
      const res = await request<{ pending_count: number }>('/editor/queue/count', {}, false)
      pendingCount.value = Number(res?.pending_count || 0)
    } catch {
      // keep existing count on transient error
    }
    return pendingCount.value
  }

  return {
    pendingCount,
    refreshPendingCount,
  }
}
