<template>
  <Teleport to="body">
    <div v-if="open" class="fixed inset-0 z-[90] flex flex-col bg-black/55 backdrop-blur-xs">
      <!-- Preview Control Bar -->
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 bg-white px-4 py-2.5 shadow-xs">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-serif text-sm font-semibold text-ink-900">草稿阅读预览</span>
          <span class="hidden text-xs text-ink-400 sm:inline">· 实时预览当前编辑器排版效果</span>
        </div>

        <div class="flex flex-wrap items-center gap-2 text-xs">
          <!-- Device Toggle -->
          <div class="inline-flex rounded-lg bg-paper-200 p-0.5">
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-md px-2.5 py-1 transition"
              :class="device === 'desktop' ? 'bg-white font-medium text-ink-900 shadow-2xs' : 'text-ink-500'"
              @click="device = 'desktop'"
            >
              <Monitor class="h-3.5 w-3.5" />
              <span>电脑</span>
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-md px-2.5 py-1 transition"
              :class="device === 'mobile' ? 'bg-white font-medium text-ink-900 shadow-2xs' : 'text-ink-500'"
              @click="device = 'mobile'"
            >
              <Smartphone class="h-3.5 w-3.5" />
              <span>手机</span>
            </button>
          </div>

          <!-- Theme Swatches -->
          <div class="hidden items-center gap-1 sm:flex">
            <button
              v-for="th in themes"
              :key="th.id"
              type="button"
              class="rounded-md border px-2 py-1 text-[11px] transition"
              :style="{
                backgroundColor: th.bg,
                color: th.fg,
                borderColor: previewTheme === th.id ? '#9a3412' : th.border,
              }"
              @click="previewTheme = th.id"
            >
              {{ th.label }}
            </button>
          </div>

          <button
            type="button"
            class="rounded-lg border px-2.5 py-1 transition"
            :class="indent ? 'border-ink-900 bg-ink-900 text-paper-50' : 'border-paper-300 bg-white text-ink-600'"
            @click="indent = !indent"
          >
            首行缩进
          </button>

          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-lg border border-paper-300 bg-paper-50 px-3 py-1 font-medium text-ink-700 hover:border-ink-900 hover:bg-white"
            @click="emit('close')"
          >
            <X class="h-3.5 w-3.5" />
            <span>关闭</span>
          </button>
        </div>
      </div>

      <!-- Scrollable Preview Viewport -->
      <div
        class="flex-1 overflow-y-auto px-3 py-5 sm:px-6 sm:py-7"
        @click.self="emit('close')"
      >
        <div
          class="reader-shell mx-auto overflow-hidden border shadow-2xl transition-all duration-200"
          :data-reader-theme="previewTheme"
          :class="
            device === 'mobile'
              ? 'w-full max-w-[390px] rounded-[28px] border-[6px] border-stone-800/90'
              : 'w-full max-w-3xl rounded-2xl border-paper-300/80'
          "
          :style="{
            '--r-font-size': device === 'mobile' ? '17px' : '18px',
            '--r-line-height': '1.9',
          }"
        >
          <article class="mx-auto max-w-[68ch] px-5 py-7 font-serif sm:px-10 sm:py-10">
            <header class="mb-7 border-b pb-5" :style="{ borderColor: 'var(--r-border)' }">
              <div v-if="subtitle" class="mb-2 font-sans text-xs tracking-wide" :style="{ color: 'var(--r-muted)' }">
                {{ subtitle }}
              </div>
              <h1 class="text-2xl font-semibold leading-snug sm:text-3xl">
                {{ title || '未命名草稿' }}
              </h1>
              <div class="mt-3 flex flex-wrap items-center gap-2 font-sans text-xs" :style="{ color: 'var(--r-muted)' }">
                <span>{{ authorName || '作者' }}</span>
                <span>·</span>
                <span>约 {{ wordCount }} 字</span>
                <span>·</span>
                <span>预览模式</span>
              </div>
              <p
                v-if="summary"
                class="mt-3.5 rounded-xl border px-3.5 py-2.5 font-sans text-xs leading-relaxed"
                :style="{ borderColor: 'var(--r-border)', color: 'var(--r-muted)' }"
              >
                {{ summary }}
              </p>
              <div v-if="tags?.length" class="mt-3 flex flex-wrap gap-1.5 font-sans">
                <span
                  v-for="t in tags"
                  :key="t"
                  class="rounded-full border px-2 py-0.5 text-[11px]"
                  :style="{ borderColor: 'var(--r-border)', color: 'var(--r-muted)' }"
                >
                  #{{ t }}
                </span>
              </div>
            </header>

            <div
              v-if="hasContent"
              class="reader-prose"
              :class="{ 'indent-paragraphs': indent }"
              v-html="contentHtml"
            />
            <div v-else class="py-16 text-center font-sans text-sm opacity-50">
              正文暂时为空，返回编辑器写下第一段文字吧。
            </div>
          </article>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { Monitor, Smartphone, X } from 'lucide-vue-next'
import type { ReaderTheme } from '~/composables/useReaderSettings'

const props = defineProps<{
  open: boolean
  title: string
  subtitle?: string
  summary?: string
  authorName?: string
  tags?: string[]
  contentHtml: string
}>()

const emit = defineEmits<{
  close: []
}>()

const device = ref<'desktop' | 'mobile'>('desktop')
const previewTheme = ref<ReaderTheme>('paper')
const indent = ref(true)

const themes: Array<{ id: ReaderTheme; label: string; bg: string; fg: string; border: string }> = [
  { id: 'paper', label: '素纸', bg: '#faf8f5', fg: '#1f1c18', border: '#e7e1d7' },
  { id: 'sepia', label: '羊皮纸', bg: '#f3ead8', fg: '#382b1e', border: '#dfd1b8' },
  { id: 'sage', label: '青岚', bg: '#e7f0e6', fg: '#1f2e21', border: '#cde0cb' },
  { id: 'dark', label: '夜墨', bg: '#141413', fg: '#d6d3cd', border: '#2c2a27' },
]

const plainText = computed(() => (props.contentHtml || '').replace(/<[^>]+>/g, ' ').trim())
const hasContent = computed(() => plainText.value.length > 0)
const wordCount = computed(() => {
  const cjk = (plainText.value.match(/[\u4e00-\u9fff\u3400-\u4dbf]/g) || []).length
  const latin = (plainText.value.match(/[A-Za-z0-9]+/g) || []).length
  return cjk + latin
})

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.open) {
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>
