<template>
  <div class="space-y-2.5">
    <!-- Selected Tags -->
    <div class="flex flex-wrap items-center gap-1.5">
      <span
        v-for="name in modelValue"
        :key="name"
        class="inline-flex items-center gap-1 rounded-full bg-ink-900 px-2.5 py-1 text-xs text-paper-50"
      >
        #{{ name }}
        <button type="button" class="ml-0.5 opacity-70 hover:opacity-100" @click="removeTag(name)">×</button>
      </span>
      <input
        v-model="inputVal"
        type="text"
        maxlength="40"
        placeholder="输入自定义标签后按回车添加（最多 8 个）"
        class="min-w-[200px] flex-1 rounded-lg border border-paper-300 bg-white px-3 py-1.5 text-xs text-ink-900 placeholder:text-ink-400 focus:border-ink-900 focus:outline-none"
        @keydown.enter.prevent="addCustomTag"
      />
      <button
        type="button"
        class="rounded-lg border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs font-medium text-ink-700 hover:bg-paper-200"
        @click="addCustomTag"
      >
        添加
      </button>
    </div>

    <!-- Preset / Popular Tags -->
    <div v-if="availableTags.length" class="flex flex-wrap items-center gap-1.5">
      <span class="text-[11px] text-ink-400">推荐标签：</span>
      <button
        v-for="tag in availableTags"
        :key="tag.id"
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-[11px] transition"
        :class="
          modelValue.includes(tag.name)
            ? 'border-ink-900 bg-ink-900 text-paper-50'
            : 'border-paper-300 bg-white text-ink-600 hover:border-ink-500'
        "
        @click="togglePreset(tag.name)"
      >
        #{{ tag.name }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Tag } from '~/types'

const props = defineProps<{
  modelValue: string[]
  availableTags: Tag[]
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

const inputVal = ref('')

function addCustomTag() {
  const clean = inputVal.value.trim().replace(/^#+/, '')
  if (!clean) return
  if (props.modelValue.includes(clean)) {
    inputVal.value = ''
    return
  }
  if (props.modelValue.length >= 8) return
  emit('update:modelValue', [...props.modelValue, clean])
  inputVal.value = ''
}

function togglePreset(name: string) {
  if (props.modelValue.includes(name)) {
    removeTag(name)
  } else if (props.modelValue.length < 8) {
    emit('update:modelValue', [...props.modelValue, name])
  }
}

function removeTag(name: string) {
  emit(
    'update:modelValue',
    props.modelValue.filter((t) => t !== name),
  )
}
</script>
