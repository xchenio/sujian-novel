export interface ToastItem {
  id: number
  type: 'success' | 'error' | 'info'
  message: string
}

let nextId = 1

export function useToast() {
  const toasts = useState<ToastItem[]>('app_toasts', () => [])

  function push(message: string, type: ToastItem['type'] = 'info', duration = 3200) {
    const id = nextId++
    toasts.value.push({ id, type, message })
    if (import.meta.client) {
      setTimeout(() => {
        toasts.value = toasts.value.filter((t) => t.id !== id)
      }, duration)
    }
  }

  return {
    toasts,
    success: (msg: string) => push(msg, 'success'),
    error: (msg: string) => push(msg, 'error', 4200),
    info: (msg: string) => push(msg, 'info'),
    remove: (id: number) => {
      toasts.value = toasts.value.filter((t) => t.id !== id)
    },
  }
}
