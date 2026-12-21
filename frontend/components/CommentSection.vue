<template>
  <div class="space-y-5">
    <!-- Top-Level Comment Composer -->
    <div v-if="isLoggedIn" class="rounded-xl border border-current/15 bg-black/[0.02] p-3.5">
      <textarea
        v-model="draftText"
        rows="3"
        maxlength="1500"
        placeholder="写下你的读后感..."
        class="w-full resize-none bg-transparent text-sm leading-relaxed placeholder:opacity-50 focus:outline-none"
      />
      <div class="mt-2 flex items-center justify-between">
        <span class="text-xs opacity-50">{{ draftText.length }} / 1500</span>
        <button
          :disabled="submitting || !draftText.trim()"
          class="rounded-lg px-4 py-1.5 text-xs font-medium text-white transition hover:opacity-90 disabled:opacity-40"
          style="background-color: var(--r-accent, #1c1917)"
          @click="submitTopComment"
        >
          {{ submitting ? '发表中...' : '发表评论' }}
        </button>
      </div>
    </div>

    <div v-else class="flex items-center justify-between rounded-xl border border-current/15 px-4 py-3 text-sm">
      <span class="opacity-75">邮箱注册成为作者后即可发表评论与投稿</span>
      <NuxtLink
        :to="`/auth/login?redirect=${encodeURIComponent(route.fullPath)}`"
        class="shrink-0 rounded-lg px-3.5 py-1.5 text-xs font-medium text-white transition hover:opacity-90"
        style="background-color: var(--r-accent, #1c1917)"
      >
        去登录
      </NuxtLink>
    </div>

    <!-- Comments List -->
    <div v-if="loading" class="py-6 text-center text-sm opacity-60">加载评论中...</div>
    <div v-else-if="comments.length === 0" class="py-8 text-center text-sm opacity-55">
      还没有评论，来写下第一条读后感吧
    </div>

    <div v-else class="space-y-4">
      <div
        v-for="item in comments"
        :key="item.id"
        class="border-b border-current/10 pb-4 last:border-b-0"
      >
        <div class="flex items-center justify-between gap-2 text-xs">
          <div class="flex flex-wrap items-center gap-2">
            <span class="font-medium">{{ item.user.nickname }}</span>
            <span v-if="item.user.role === 'featured_author'" class="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-700">
              特约作者
            </span>
            <span v-else-if="item.user.role === 'editor' || item.user.role === 'super_admin'" class="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] text-emerald-700">
              编辑
            </span>
            <span class="opacity-50">{{ formatDate(item.created_at) }}</span>
          </div>
          <div class="flex items-center gap-3 opacity-60">
            <button v-if="isLoggedIn" class="hover:opacity-100" @click="startReply(item, item.id)">回复</button>
            <button
              v-if="canDelete(item)"
              class="text-rose-500 hover:opacity-100"
              @click="removeComment(item.id)"
            >
              删除
            </button>
          </div>
        </div>

        <p class="mt-2 whitespace-pre-wrap text-sm leading-relaxed opacity-90">{{ item.content }}</p>

        <!-- Replies Thread (Supports Replying to Any Reply with @mention) -->
        <div v-if="item.replies?.length" class="mt-3 space-y-2.5 border-l-2 border-current/15 pl-3.5">
          <div v-for="rep in item.replies" :key="rep.id" class="text-sm">
            <div class="flex items-center justify-between gap-2 text-xs">
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="font-medium">{{ rep.user.nickname }}</span>
                <span v-if="rep.user.role === 'featured_author'" class="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-700">
                  特约作者
                </span>
                <span v-else-if="rep.user.role === 'editor' || rep.user.role === 'super_admin'" class="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] text-emerald-700">
                  编辑
                </span>
                <template v-if="rep.reply_to_user">
                  <span class="opacity-50">回复</span>
                  <span class="font-medium opacity-80">@{{ rep.reply_to_user.nickname }}</span>
                </template>
                <span class="opacity-50">{{ formatDate(rep.created_at) }}</span>
              </div>
              <div class="flex shrink-0 items-center gap-3 opacity-60">
                <button v-if="isLoggedIn" class="hover:opacity-100" @click="startReply(rep, item.id)">回复</button>
                <button
                  v-if="canDelete(rep)"
                  class="text-rose-500 hover:opacity-100"
                  @click="removeComment(rep.id)"
                >
                  删除
                </button>
              </div>
            </div>
            <p class="mt-1 whitespace-pre-wrap text-sm leading-relaxed opacity-85">{{ rep.content }}</p>
          </div>
        </div>

        <!-- Inline Reply Composer (Directly Under This Thread) -->
        <div
          v-if="isLoggedIn && replyTo && activeThreadId === item.id"
          class="mt-3 ml-3.5 rounded-xl border border-current/15 bg-black/[0.02] p-3"
        >
          <div class="mb-1.5 flex items-center justify-between text-xs">
            <span class="opacity-70">
              回复 <strong class="font-medium opacity-100">@{{ replyTo.user.nickname }}</strong>
            </span>
            <button class="opacity-60 hover:opacity-100" @click="cancelReply">取消</button>
          </div>
          <textarea
            ref="replyInputRef"
            v-model="replyText"
            rows="2"
            maxlength="1500"
            :placeholder="`回复 @${replyTo.user.nickname}...`"
            class="w-full resize-none bg-transparent text-sm leading-relaxed placeholder:opacity-50 focus:outline-none"
          />
          <div class="mt-2 flex items-center justify-between">
            <span class="text-[11px] opacity-50">{{ replyText.length }} / 1500</span>
            <button
              :disabled="submittingReply || !replyText.trim()"
              class="rounded-lg px-3.5 py-1 text-xs font-medium text-white transition hover:opacity-90 disabled:opacity-40"
              style="background-color: var(--r-accent, #1c1917)"
              @click="submitReply"
            >
              {{ submittingReply ? '发送中...' : '发送回复' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { CommentItem } from '~/types'

const props = defineProps<{
  workId: number
  chapterId?: number | null
}>()

const route = useRoute()
const { user, isLoggedIn, isEditor } = useAuth()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const comments = ref<CommentItem[]>([])
const loading = ref(false)
const submitting = ref(false)
const submittingReply = ref(false)
const draftText = ref('')
const replyTo = ref<CommentItem | null>(null)
const activeThreadId = ref<number | null>(null)
const replyText = ref('')
const replyInputRef = ref<HTMLTextAreaElement[] | HTMLTextAreaElement | null>(null)

async function loadComments() {
  loading.value = true
  try {
    const query: Record<string, any> = { work_id: props.workId }
    if (props.chapterId) query.chapter_id = props.chapterId
    comments.value = await request<CommentItem[]>('/public/comments', { query })
  } catch {
    comments.value = []
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.workId, props.chapterId],
  () => {
    cancelReply()
    loadComments()
  },
  { immediate: true },
)

function canDelete(item: CommentItem) {
  if (!user.value) return false
  return item.user.id === user.value.id || isEditor.value
}

function startReply(target: CommentItem, threadRootId: number) {
  replyTo.value = target
  activeThreadId.value = threadRootId
  nextTick(() => {
    const el = Array.isArray(replyInputRef.value) ? replyInputRef.value[0] : replyInputRef.value
    el?.focus()
  })
}

function cancelReply() {
  replyTo.value = null
  activeThreadId.value = null
  replyText.value = ''
}

async function submitTopComment() {
  if (!draftText.value.trim()) return
  submitting.value = true
  try {
    await request('/comments', {
      method: 'POST',
      body: {
        work_id: props.workId,
        chapter_id: props.chapterId || null,
        parent_id: null,
        content: draftText.value.trim(),
      },
    })
    draftText.value = ''
    toast.success('评论已发表')
    await loadComments()
  } catch (err) {
    toast.error(extractErrorMessage(err, '评论发表失败'))
  } finally {
    submitting.value = false
  }
}

async function submitReply() {
  if (!replyTo.value || !replyText.value.trim()) return
  submittingReply.value = true
  try {
    await request('/comments', {
      method: 'POST',
      body: {
        work_id: props.workId,
        chapter_id: props.chapterId || null,
        parent_id: replyTo.value.id,
        content: replyText.value.trim(),
      },
    })
    cancelReply()
    toast.success('回复已发表')
    await loadComments()
  } catch (err) {
    toast.error(extractErrorMessage(err, '回复发表失败'))
  } finally {
    submittingReply.value = false
  }
}

async function removeComment(id: number) {
  try {
    await request(`/comments/${id}`, { method: 'DELETE' })
    toast.success('评论已删除')
    await loadComments()
  } catch (err) {
    toast.error(extractErrorMessage(err, '删除失败'))
  }
}
</script>
