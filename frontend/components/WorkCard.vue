<template>
  <NuxtLink
    :to="targetUrl"
    class="group flex min-h-[164px] gap-4 rounded-2xl border border-paper-300/80 bg-white p-4 transition duration-200 hover:border-ink-400/60 hover:shadow-sm sm:min-h-[176px] sm:gap-5 sm:p-5"
  >
    <div
      v-if="work.cover_url"
      class="h-28 w-20 shrink-0 self-center overflow-hidden rounded-xl border border-paper-200 bg-paper-200 sm:h-[132px] sm:w-24"
    >
      <SmartImg
        :src="work.cover_url"
        :alt="work.title"
        loading="lazy"
        class="h-full w-full object-cover transition duration-300 group-hover:scale-105"
      />
    </div>

    <div class="flex min-w-0 flex-1 flex-col justify-between">
      <div>
        <div class="flex items-start justify-between gap-2.5">
          <h3 class="min-w-0 flex-1 line-clamp-1 font-serif text-base font-semibold text-ink-900 group-hover:text-accent-600 sm:text-lg">
            {{ work.title }}
          </h3>

          <div class="flex shrink-0 items-center gap-1.5 pt-0.5 text-[11px]">
            <span
              class="rounded-full px-2 py-0.5 font-medium"
              :class="
                work.work_type === 'single'
                  ? 'bg-stone-100 text-stone-700'
                  : 'bg-amber-50 text-amber-800'
              "
            >
              {{ work.work_type === 'single' ? singleLabel : collectionLabel }}
            </span>
            <span
              v-if="work.category"
              class="rounded-full bg-paper-200/90 px-2 py-0.5 text-ink-600"
            >
              {{ work.category.name }}
            </span>
          </div>
        </div>

        <p
          v-if="displaySummary"
          class="mt-1.5 text-sm leading-relaxed text-ink-500"
          :class="hasLatestChapter ? 'line-clamp-2' : 'line-clamp-3'"
        >
          {{ displaySummary }}
        </p>

        <div
          v-if="hasLatestChapter"
          class="mt-2 flex h-5 items-center gap-1.5 text-xs"
        >
          <span class="shrink-0 rounded-md border border-paper-300/70 bg-paper-50 px-1.5 py-0.5 text-[10px] font-medium leading-none text-ink-500">
            更新至
          </span>
          <span
            class="min-w-0 truncate text-ink-600 transition hover:text-accent-600 hover:underline underline-offset-2"
            :title="`直达最新篇目：${work.latest_chapter_title}`"
            @click.prevent.stop="openLatestChapter"
          >
            {{ work.latest_chapter_title }}
          </span>
        </div>
      </div>

      <div class="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-400">
        <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5">
          <span class="font-medium text-ink-600">{{ work.author.nickname }}</span>
          <span
            v-if="work.author.role === 'featured_author'"
            class="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] text-amber-700"
          >
            特约
          </span>
          <span>·</span>
          <span>{{ formatWords(work.word_count) }}</span>
          <template v-if="work.work_type === 'collection' && work.serial_status">
            <span>·</span>
            <span>{{ work.serial_status === 'completed' ? '已完结' : '连载中' }} {{ work.chapter_count }} 篇</span>
          </template>
          <span class="hidden sm:inline">·</span>
          <span class="hidden sm:inline">{{ formatDate(work.last_chapter_at || work.published_at || work.created_at) }}</span>
        </div>

        <div class="flex items-center gap-3 text-[11px] text-ink-400">
          <div v-if="work.tags?.length" class="hidden items-center gap-1.5 sm:flex">
            <span v-for="t in work.tags.slice(0, 3)" :key="t.id">#{{ t.name }}</span>
          </div>
          <span class="inline-flex items-center gap-1" title="浏览量">
            <Eye class="h-3.5 w-3.5 opacity-70" />
            <span>{{ formatCount(work.view_count) }}</span>
          </span>
          <span class="inline-flex items-center gap-1" title="点赞量">
            <Heart class="h-3.5 w-3.5 opacity-70" />
            <span>{{ formatCount(work.like_count) }}</span>
          </span>
          <span class="inline-flex items-center gap-1" title="评论量">
            <MessageCircle class="h-3.5 w-3.5 opacity-70" />
            <span>{{ formatCount(work.comment_count || 0) }}</span>
          </span>
        </div>
      </div>
    </div>
  </NuxtLink>
</template>

<script setup lang="ts">
import { Eye, Heart, MessageCircle } from 'lucide-vue-next'
import type { WorkCard } from '~/types'

const props = defineProps<{ work: WorkCard }>()
const router = useRouter()
const { singleLabel, collectionLabel } = useSiteConfig()

const hasLatestChapter = computed(
  () => props.work.work_type === 'collection' && Boolean(props.work.latest_chapter_title),
)

const displaySummary = computed(() => {
  const manual = (props.work.summary || '').trim()
  if (manual) return manual
  if (props.work.work_type === 'single') {
    return (props.work.excerpt || '').trim()
  }
  return ''
})

const targetUrl = computed(() =>
  props.work.work_type === 'single'
    ? `/singles/${props.work.id}`
    : `/collections/${props.work.id}`,
)

function openLatestChapter() {
  if (props.work.latest_chapter_id) {
    router.push(`/collections/${props.work.id}/chapters/${props.work.latest_chapter_id}`)
  } else {
    router.push(targetUrl.value)
  }
}
</script>
