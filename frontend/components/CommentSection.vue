<template>
  <div class="space-y-5">
    <!-- Top-Level Comment Composer -->
    <div v-if="isLoggedIn" class="rounded-xl border border-current/15 bg-black/[0.02] p-3.5">
      <input
        v-model="honeypotWebsite"
        type="text"
        name="website"
        tabindex="-1"
        autocomplete="off"
        aria-hidden="true"
        class="pointer-events-none fixed -left-[9999px] h-0 w-0 opacity-0"
      />
      <textarea
        v-model="draftText"
        rows="3"
        maxlength="1500"
        placeholder="写下你的读后感..."
        class="w-full resize-none bg-transparent text-sm leading-relaxed placeholder:opacity-50 focus:outline-none"
      />
      <div v-if="needsCommentCaptcha" class="mt-2.5 border-t border-current/10 pt-2.5">
        <HumanVerify ref="topVerifyRef" scene="comment" compact />
      </div>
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
              @click="requestDelete(item, false)"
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
                  @click="requestDelete(rep, true)"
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
          <div v-if="needsCommentCaptcha" class="mt-2 border-t border-current/10 pt-2">
            <HumanVerify ref="replyVerifyRef" scene="comment" compact />
          </div>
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

    <!-- Delete Confirmation Modal (Teleported so it works cleanly inside reader drawers too) -->
    <Teleport to="body">
      <div
        v-if="pendingDelete"
        class="fixed inset-0 z-[90] flex items-center justify-center bg-black/45 px-4 backdrop-blur-[2px]"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-comment-title"
        @click.self="cancelDelete"
      >
        <div class="w-full max-w-sm rounded-2xl border border-paper-200 bg-white p-5 text-ink-900 shadow-2xl">
          <h3 id="delete-comment-title" class="text-base font-semibold text-ink-900">
            确认删除这条{{ pendingDelete.isReply ? '回复' : '评论' }}？
          </h3>
          <p class="mt-1.5 text-xs leading-relaxed text-ink-500">
            删除后前台将不再展示该内容，操作不可撤销。
            <span v-if="!pendingDelete.isReply && pendingDelete.replyCount > 0" class="font-medium text-rose-600">
              注意：该主评论下有 {{ pendingDelete.replyCount }} 条回复，删除后将连带删除所有子回复。
            </span>
          </p>

          <div class="mt-3 rounded-xl border border-paper-200 bg-paper-50 px-3 py-2.5 text-xs text-ink-700">
            <div class="mb-1 flex items-center justify-between text-[11px] text-ink-400">
              <span class="font-medium text-ink-600">{{ pendingDelete.authorName }}</span>
              <span>{{ pendingDelete.isReply ? '回复' : '评论' }}</span>
            </div>
            <p class="line-clamp-3 whitespace-pre-wrap break-words leading-relaxed">
              {{ pendingDelete.excerpt }}
            </p>
          </div>

          <div class="mt-5 flex items-center justify-end gap-2.5">
            <button
              type="button"
              :disabled="deleting"
              class="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-medium text-ink-700 transition hover:bg-paper-100 disabled:opacity-50"
              @click="cancelDelete"
            >
              取消
            </button>
            <button
              type="button"
              :disabled="deleting"
              class="rounded-xl bg-rose-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-rose-700 disabled:opacity-50"
              @click="confirmDelete"
            >
              {{ deleting ? '删除中...' : '确认删除' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import type { CommentItem } from '~/types'

const props = defineProps<{
  workId: number
  chapterId?: number | null
  workAuthorId?: number | null
}>()

const route = useRoute()
const { user, isLoggedIn, isEditor, isExemptFromReview } = useAuth()
const { security } = useSiteConfig()
const { request, extractErrorMessage } = useApi()
const toast = useToast()

const comments = ref<CommentItem[]>([])
const loading = ref(false)
const submitting = ref(false)
const submittingReply = ref(false)
const draftText = ref('')
const honeypotWebsite = ref('')
const replyTo = ref<CommentItem | null>(null)
const activeThreadId = ref<number | null>(null)
const replyText = ref('')
const replyInputRef = ref<HTMLTextAreaElement[] | HTMLTextAreaElement | null>(null)
type VerifyHandle = {
  isActive: boolean
  isReady: boolean
  getPayload: () => { captcha_token?: string; captcha_answer?: string }
  reset: () => void
}
const topVerifyRef = ref<VerifyHandle | null>(null)
const replyVerifyRef = ref<VerifyHandle[] | VerifyHandle | null>(null)
const needsCommentCaptcha = computed(
  () =>
    Boolean(security.value.captcha_on_comment) &&
    security.value.captcha_provider !== 'none' &&
    !isExemptFromReview.value,
)
const deleting = ref(false)
const pendingDelete = ref<{
  id: number
  isReply: boolean
  authorName: string
  excerpt: string
  replyCount: number
} | null>(null)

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
  if (isEditor.value) return true
  if (item.user.id === user.value.id) return true
  if (props.workAuthorId && props.workAuthorId === user.value.id) return true
  return false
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
  if (needsCommentCaptcha.value && topVerifyRef.value?.isActive && !topVerifyRef.value?.isReady) {
    toast.error('请先完成人机安全验证')
    return
  }
  submitting.value = true
  try {
    const captchaPayload = needsCommentCaptcha.value ? topVerifyRef.value?.getPayload() || {} : {}
    const res = await request<CommentItem & { status?: string }>('/comments', {
      method: 'POST',
      body: {
        work_id: props.workId,
        chapter_id: props.chapterId || null,
        parent_id: null,
        content: draftText.value.trim(),
        website: honeypotWebsite.value,
        ...captchaPayload,
      },
    })
    draftText.value = ''
    topVerifyRef.value?.reset()
    if (res?.status === 'pending') {
      toast.info('评论已提交，审核通过后将公开展示')
    } else {
      toast.success('评论已发表')
      await loadComments()
    }
  } catch (err) {
    toast.error(extractErrorMessage(err, '评论发表失败'))
    topVerifyRef.value?.reset()
  } finally {
    submitting.value = false
  }
}

async function submitReply() {
  if (!replyTo.value || !replyText.value.trim()) return
  const replyVerify = Array.isArray(replyVerifyRef.value) ? replyVerifyRef.value[0] : replyVerifyRef.value
  if (needsCommentCaptcha.value && replyVerify?.isActive && !replyVerify?.isReady) {
    toast.error('请先完成人机安全验证')
    return
  }
  submittingReply.value = true
  try {
    const captchaPayload = needsCommentCaptcha.value ? replyVerify?.getPayload() || {} : {}
    const res = await request<CommentItem & { status?: string }>('/comments', {
      method: 'POST',
      body: {
        work_id: props.workId,
        chapter_id: props.chapterId || null,
        parent_id: replyTo.value.id,
        content: replyText.value.trim(),
        website: honeypotWebsite.value,
        ...captchaPayload,
      },
    })
    cancelReply()
    replyVerify?.reset()
    if (res?.status === 'pending') {
      toast.info('回复已提交，审核通过后将公开展示')
    } else {
      toast.success('回复已发表')
      await loadComments()
    }
  } catch (err) {
    toast.error(extractErrorMessage(err, '回复发表失败'))
    replyVerify?.reset()
  } finally {
    submittingReply.value = false
  }
}

function requestDelete(item: CommentItem, isReply: boolean) {
  pendingDelete.value = {
    id: item.id,
    isReply,
    authorName: item.user.nickname,
    excerpt: item.content.length > 120 ? `${item.content.slice(0, 120)}...` : item.content,
    replyCount: isReply ? 0 : item.replies?.length || 0,
  }
}

function cancelDelete() {
  if (deleting.value) return
  pendingDelete.value = null
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && pendingDelete.value) {
    cancelDelete()
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})

async function confirmDelete() {
  if (!pendingDelete.value || deleting.value) return
  const targetId = pendingDelete.value.id
  deleting.value = true
  try {
    await request(`/comments/${targetId}`, { method: 'DELETE' })
    if (replyTo.value?.id === targetId || activeThreadId.value === targetId) {
      cancelReply()
    }
    pendingDelete.value = null
    toast.success('评论已删除')
    await loadComments()
  } catch (err) {
    toast.error(extractErrorMessage(err, '删除失败'))
  } finally {
    deleting.value = false
  }
}
</script>
