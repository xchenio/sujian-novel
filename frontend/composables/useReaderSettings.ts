export type ReaderTheme = 'paper' | 'dark' | 'sepia' | 'sage'
export type ReaderFont = 'serif' | 'sans'

export interface ReaderSettings {
  theme: ReaderTheme
  fontSize: number
  lineHeight: number
  fontFamily: ReaderFont
  paragraphIndent: boolean
}

const SETTINGS_KEY = 'sujian_reader_settings_v1'
const PROGRESS_KEY = 'sujian_reader_progress_v1'

const DEFAULT_SETTINGS: ReaderSettings = {
  theme: 'paper',
  fontSize: 18,
  lineHeight: 1.9,
  fontFamily: 'serif',
  paragraphIndent: true,
}

export function useReaderSettings() {
  const settings = useState<ReaderSettings>('reader_settings', () => ({ ...DEFAULT_SETTINGS }))
  const loaded = useState<boolean>('reader_settings_loaded', () => false)

  function load() {
    if (!import.meta.client || loaded.value) return
    try {
      const raw = localStorage.getItem(SETTINGS_KEY)
      if (raw) {
        const parsed = JSON.parse(raw)
        settings.value = { ...DEFAULT_SETTINGS, ...parsed }
      }
    } catch {
      // ignore invalid storage
    }
    loaded.value = true
  }

  function update(patch: Partial<ReaderSettings>) {
    settings.value = { ...settings.value, ...patch }
    if (import.meta.client) {
      try {
        localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings.value))
      } catch {
        // ignore quota error
      }
    }
  }

  function saveLocalProgress(workId: number, payload: { chapterId?: number; scrollRatio: number }) {
    if (!import.meta.client) return
    try {
      const all = JSON.parse(localStorage.getItem(PROGRESS_KEY) || '{}')
      all[String(workId)] = { ...payload, updatedAt: Date.now() }
      localStorage.setItem(PROGRESS_KEY, JSON.stringify(all))
    } catch {
      // ignore
    }
  }

  function getLocalProgress(workId: number): { chapterId?: number; scrollRatio: number } | null {
    if (!import.meta.client) return null
    try {
      const all = JSON.parse(localStorage.getItem(PROGRESS_KEY) || '{}')
      return all[String(workId)] || null
    } catch {
      return null
    }
  }

  return {
    settings,
    load,
    update,
    saveLocalProgress,
    getLocalProgress,
  }
}
