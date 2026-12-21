<template>
  <div class="overflow-hidden rounded-2xl border border-paper-300 bg-white">
    <!-- Clean Sticky Mini Toolbar -->
    <div
      v-if="editor"
      class="flex flex-wrap items-center justify-between gap-2 border-b border-paper-200 bg-paper-50 px-3 py-2"
    >
      <div class="flex flex-wrap items-center gap-1">
        <button
          type="button"
          class="rounded-md px-2.5 py-1 text-xs font-semibold transition"
          :class="editor.isActive('bold') ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:bg-paper-200'"
          @click="editor.chain().focus().toggleBold().run()"
        >
          B
        </button>
        <button
          type="button"
          class="rounded-md px-2.5 py-1 text-xs italic transition"
          :class="editor.isActive('italic') ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:bg-paper-200'"
          @click="editor.chain().focus().toggleItalic().run()"
        >
          I
        </button>
        <button
          type="button"
          class="rounded-md px-2.5 py-1 text-xs transition"
          :class="editor.isActive('heading', { level: 2 }) ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:bg-paper-200'"
          @click="editor.chain().focus().toggleHeading({ level: 2 }).run()"
        >
          小标题
        </button>
        <button
          type="button"
          class="rounded-md px-2.5 py-1 text-xs transition"
          :class="editor.isActive('blockquote') ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:bg-paper-200'"
          @click="editor.chain().focus().toggleBlockquote().run()"
        >
          引用
        </button>
        <button
          type="button"
          class="rounded-md px-2.5 py-1 text-xs text-ink-600 transition hover:bg-paper-200"
          @click="editor.chain().focus().setHorizontalRule().run()"
        >
          分割线
        </button>
      </div>

      <div class="flex items-center gap-3 text-xs text-ink-400">
        <span>约 {{ wordCount }} 字</span>
        <div class="flex items-center gap-1">
          <button
            type="button"
            class="rounded p-1 hover:bg-paper-200 disabled:opacity-30"
            :disabled="!editor.can().undo()"
            title="撤销"
            @click="editor.chain().focus().undo().run()"
          >
            <Undo2 class="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            class="rounded p-1 hover:bg-paper-200 disabled:opacity-30"
            :disabled="!editor.can().redo()"
            title="重做"
            @click="editor.chain().focus().redo().run()"
          >
            <Redo2 class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>

    <!-- Editor Canvas -->
    <div class="px-4 py-4 sm:px-6 sm:py-5">
      <EditorContent :editor="editor" class="font-serif text-ink-900" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { Redo2, Undo2 } from 'lucide-vue-next'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import Placeholder from '@tiptap/extension-placeholder'

const props = withDefaults(
  defineProps<{
    modelValue: string
    placeholder?: string
  }>(),
  {
    placeholder: '开始书写你的故事……支持直接粘贴纯文本，系统将自动保留段落。',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const editor = useEditor({
  content: props.modelValue || '',
  extensions: [
    StarterKit.configure({
      heading: { levels: [2, 3] },
    }),
    Placeholder.configure({
      placeholder: props.placeholder,
    }),
  ],
  onUpdate: ({ editor }) => {
    emit('update:modelValue', editor.getHTML())
  },
})

watch(
  () => props.modelValue,
  (val) => {
    if (!editor.value) return
    if (editor.value.getHTML() !== val) {
      editor.value.commands.setContent(val || '', false)
    }
  },
)

const wordCount = computed(() => {
  const raw = (props.modelValue || '').replace(/<[^>]+>/g, ' ').trim()
  const cjk = (raw.match(/[\u4e00-\u9fff\u3400-\u4dbf]/g) || []).length
  const latin = (raw.match(/[A-Za-z0-9]+/g) || []).length
  return cjk + latin
})

onBeforeUnmount(() => {
  editor.value?.destroy()
})
</script>
