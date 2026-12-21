<template>
  <nav
    v-if="totalPages > 1"
    class="flex flex-col items-center justify-between gap-3 pt-4 sm:flex-row"
    aria-label="分页导航"
  >
    <div class="text-xs text-ink-400">
      共 <strong class="font-medium text-ink-700">{{ total }}</strong> 篇 · 第 {{ page }} / {{ totalPages }} 页
    </div>

    <div class="flex flex-wrap items-center justify-center gap-1.5 text-xs">
      <button
        type="button"
        :disabled="page <= 1"
        class="inline-flex h-8 items-center rounded-lg border border-paper-300 bg-white px-2.5 text-ink-600 transition hover:border-ink-900 hover:text-ink-900 disabled:cursor-not-allowed disabled:opacity-40"
        @click="go(page - 1)"
      >
        上一页
      </button>

      <template v-for="(item, idx) in pageItems" :key="`${item}-${idx}`">
        <span
          v-if="item === '...'"
          class="inline-flex h-8 w-7 items-center justify-center text-ink-400 select-none"
        >
          …
        </span>
        <button
          v-else
          type="button"
          class="inline-flex h-8 min-w-[2rem] items-center justify-center rounded-lg border px-2 font-medium tabular-nums transition"
          :class="
            item === page
              ? 'border-ink-900 bg-ink-900 text-paper-50 shadow-xs'
              : 'border-paper-300 bg-white text-ink-700 hover:border-ink-900 hover:text-ink-900'
          "
          :aria-current="item === page ? 'page' : undefined"
          @click="go(item)"
        >
          {{ item }}
        </button>
      </template>

      <button
        type="button"
        :disabled="page >= totalPages"
        class="inline-flex h-8 items-center rounded-lg border border-paper-300 bg-white px-2.5 text-ink-600 transition hover:border-ink-900 hover:text-ink-900 disabled:cursor-not-allowed disabled:opacity-40"
        @click="go(page + 1)"
      >
        下一页
      </button>
    </div>
  </nav>
</template>

<script setup lang="ts">
const props = defineProps<{
  page: number
  pageSize: number
  total: number
}>()

const emit = defineEmits<{
  change: [page: number]
}>()

const totalPages = computed(() => Math.max(1, Math.ceil(props.total / Math.max(1, props.pageSize))))

const pageItems = computed<Array<number | '...'>>(() => {
  const total = totalPages.value
  const cur = props.page
  if (total <= 7) {
    return Array.from({ length: total }, (_, i) => i + 1)
  }

  const pages = new Set<number>([1, total, cur - 1, cur, cur + 1])
  if (cur <= 3) {
    pages.add(2)
    pages.add(3)
    pages.add(4)
  }
  if (cur >= total - 2) {
    pages.add(total - 1)
    pages.add(total - 2)
    pages.add(total - 3)
  }

  const sorted = [...pages].filter((p) => p >= 1 && p <= total).sort((a, b) => a - b)
  const result: Array<number | '...'> = []
  for (let i = 0; i < sorted.length; i++) {
    if (i > 0 && sorted[i] - sorted[i - 1] > 1) {
      result.push('...')
    }
    result.push(sorted[i])
  }
  return result
})

function go(target: number) {
  if (target < 1 || target > totalPages.value || target === props.page) return
  emit('change', target)
}
</script>
