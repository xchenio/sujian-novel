<template>
  <div class="space-y-8">
    <div>
      <h1 class="font-serif text-2xl font-semibold text-ink-900">分类与标签管理</h1>
      <p class="mt-1 text-xs text-ink-500">自由定义「集」与「单篇」的具体分类，以及管理全站自定义标签与同义词合并</p>
    </div>

    <!-- Categories Section -->
    <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5">
      <h2 class="text-sm font-semibold text-ink-900">分类配置</h2>

      <form class="grid gap-3 sm:grid-cols-12" @submit.prevent="createCategory">
        <input
          v-model="catName"
          type="text"
          required
          placeholder="分类名称，如：长篇连载 / 散文集 / 诗集"
          class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm sm:col-span-4 focus:border-ink-900 focus:bg-white focus:outline-none"
        />
        <select
          v-model="catScope"
          class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm sm:col-span-3 focus:border-ink-900 focus:outline-none"
        >
          <option value="collection">仅用于「集」</option>
          <option value="single">仅用于「单篇」</option>
          <option value="both">单篇与集通用</option>
        </select>
        <input
          v-model.number="catOrder"
          type="number"
          placeholder="排序"
          class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm sm:col-span-2 focus:border-ink-900 focus:bg-white focus:outline-none"
        />
        <button
          type="submit"
          class="rounded-xl bg-ink-900 px-4 py-2 text-xs font-medium text-paper-50 hover:bg-ink-700 sm:col-span-3"
        >
          + 添加分类
        </button>
      </form>

      <div class="divide-y divide-paper-200">
        <div
          v-for="c in categories"
          :key="c.id"
          class="flex flex-col justify-between gap-3 py-3 sm:flex-row sm:items-center"
        >
          <div class="flex flex-wrap items-center gap-2 text-sm">
            <span class="font-medium text-ink-900">{{ c.name }}</span>
            <span class="rounded-full bg-paper-200 px-2 py-0.5 text-[11px] text-ink-600">
              {{ c.scope === 'collection' ? '集分类' : c.scope === 'single' ? '单篇分类' : '通用' }}
            </span>
            <span class="text-xs text-ink-400">排序: {{ c.sort_order }}</span>
            <span v-if="!c.is_active" class="rounded bg-stone-100 px-1.5 py-0.5 text-[10px] text-stone-500">已隐藏</span>
          </div>

          <div class="flex items-center gap-2 text-xs">
            <button
              class="rounded-lg border border-paper-300 px-2.5 py-1 text-ink-600 hover:border-ink-900"
              @click="toggleCatActive(c)"
            >
              {{ c.is_active ? '隐藏' : '启用' }}
            </button>
            <button
              class="rounded-lg border border-rose-200 px-2.5 py-1 text-rose-600 hover:bg-rose-50"
              @click="deleteCategory(c)"
            >
              删除
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- Tags Section -->
    <section class="space-y-4 rounded-2xl border border-paper-300/80 bg-white p-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 class="text-sm font-semibold text-ink-900">标签治理（共 {{ tags.length }} 个）</h2>
        <form class="flex items-center gap-2" @submit.prevent="createTag">
          <input
            v-model="newTagName"
            type="text"
            placeholder="新增预设标签..."
            class="rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs focus:border-ink-900 focus:bg-white focus:outline-none"
          />
          <button type="submit" class="rounded-xl bg-ink-900 px-3.5 py-1.5 text-xs font-medium text-paper-50">
            + 添加标签
          </button>
        </form>
      </div>

      <div class="flex flex-wrap gap-2">
        <div
          v-for="t in tags"
          :key="t.id"
          class="inline-flex items-center gap-2 rounded-xl border border-paper-300 bg-paper-50 px-3 py-1.5 text-xs"
        >
          <span class="font-medium text-ink-900">#{{ t.name }}</span>
          <span class="text-ink-400">({{ t.usage_count }})</span>
          <button
            class="rounded px-1.5 py-0.5 text-[10px]"
            :class="t.is_featured ? 'bg-amber-100 text-amber-800' : 'bg-white text-ink-500'"
            @click="toggleTagFeatured(t)"
          >
            {{ t.is_featured ? '首页精选' : '设为精选' }}
          </button>
          <button class="text-rose-500 hover:underline" @click="deleteTag(t)">删</button>
        </div>
      </div>

      <!-- Tag Merge Tool -->
      <div v-if="tags.length >= 2" class="border-t border-paper-200 pt-4">
        <div class="mb-2 text-xs font-medium text-ink-600">合并同义标签（将源标签下的作品归并到目标标签）</div>
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <select v-model="mergeSrc" class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1.5">
            <option :value="null">选择源标签（将被移除）</option>
            <option v-for="t in tags" :key="t.id" :value="t.id">#{{ t.name }}</option>
          </select>
          <span>→ 合并至 →</span>
          <select v-model="mergeDst" class="rounded-lg border border-paper-300 bg-paper-50 px-2.5 py-1.5">
            <option :value="null">选择目标标签（保留）</option>
            <option v-for="t in tags" :key="t.id" :value="t.id">#{{ t.name }}</option>
          </select>
          <button
            :disabled="!mergeSrc || !mergeDst || mergeSrc === mergeDst"
            class="rounded-lg bg-ink-900 px-3 py-1.5 text-paper-50 disabled:opacity-40"
            @click="mergeTags"
          >
            执行合并
          </button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import type { Category, Tag } from '~/types'

definePageMeta({ layout: 'dashboard', middleware: 'admin' })

const { request, extractErrorMessage } = useApi()
const toast = useToast()

const categories = ref<Category[]>([])
const tags = ref<Tag[]>([])

const catName = ref('')
const catScope = ref<'collection' | 'single' | 'both'>('collection')
const catOrder = ref(0)

const newTagName = ref('')
const mergeSrc = ref<number | null>(null)
const mergeDst = ref<number | null>(null)

async function load() {
  const [cats, tgs] = await Promise.all([
    request<Category[]>('/admin/categories'),
    request<Tag[]>('/admin/tags'),
  ])
  categories.value = cats
  tags.value = tgs
}

onMounted(load)

async function createCategory() {
  try {
    await request('/admin/categories', {
      method: 'POST',
      body: { name: catName.value.trim(), scope: catScope.value, sort_order: catOrder.value || 0 },
    })
    catName.value = ''
    toast.success('分类已添加')
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function toggleCatActive(c: Category) {
  await request(`/admin/categories/${c.id}`, {
    method: 'PATCH',
    body: { is_active: !c.is_active },
  })
  await load()
}

async function deleteCategory(c: Category) {
  if (!confirm(`确定删除分类「${c.name}」吗？关联作品的分类将变为未分类。`)) return
  await request(`/admin/categories/${c.id}`, { method: 'DELETE' })
  toast.success('分类已删除')
  await load()
}

async function createTag() {
  if (!newTagName.value.trim()) return
  try {
    await request('/admin/tags', { method: 'POST', body: { name: newTagName.value.trim(), is_featured: true } })
    newTagName.value = ''
    toast.success('标签已创建')
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}

async function toggleTagFeatured(t: Tag) {
  await request(`/admin/tags/${t.id}`, { method: 'PATCH', body: { is_featured: !t.is_featured } })
  await load()
}

async function deleteTag(t: Tag) {
  if (!confirm(`确定删除标签 #${t.name} 吗？`)) return
  await request(`/admin/tags/${t.id}`, { method: 'DELETE' })
  await load()
}

async function mergeTags() {
  if (!mergeSrc.value || !mergeDst.value) return
  try {
    const res = await request<{ message: string }>('/admin/tags/merge', {
      method: 'POST',
      body: { source_tag_id: mergeSrc.value, target_tag_id: mergeDst.value },
    })
    toast.success(res.message)
    mergeSrc.value = null
    mergeDst.value = null
    await load()
  } catch (err) {
    toast.error(extractErrorMessage(err))
  }
}
</script>
