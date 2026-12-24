<template>
  <section class="info-discussion" :aria-labelledby="enabled ? 'info-discussion-title' : undefined">
    <div v-if="stats" class="info-engagement" aria-live="polite">
      <span>阅读 {{ stats.read_count }}</span>
      <button v-if="enabled" type="button" class="info-action info-post-like" :aria-pressed="stats.liked" :disabled="postLiking" @click="likePost">
        {{ stats.liked ? '已点赞' : '点赞' }} {{ stats.like_count }}
      </button>
      <span v-if="enabled">留言与回复 {{ stats.comment_count }}</span>
    </div>
    <p v-else-if="statsError" role="alert" class="info-discussion-error">
      {{ statsError }} <button type="button" class="info-action" @click="loadStats">重试</button>
    </p>
    <p v-else class="info-discussion-note">正在加载阅读信息…</p>
    <template v-if="enabled">
    <h2 id="info-discussion-title">留言</h2>
    <form class="info-comment-form" @submit.prevent="submit">
      <div v-if="replyTarget" class="info-reply-target">
        回复 {{ replyTarget.author.name }}
        <button type="button" class="info-action" @click="replyTarget = null">取消回复</button>
      </div>
      <label for="info-comment-draft">{{ replyTarget ? '写下你的回复' : '写下你的留言' }}</label>
      <textarea id="info-comment-draft" ref="textarea" v-model="draft" rows="3" maxlength="1000" :disabled="sending"
        placeholder="友善交流，支持表情，最多 1000 字" @keydown.ctrl.enter.prevent="submit" />
      <div class="info-comment-toolbar">
        <button type="button" class="info-action" :aria-expanded="showEmoji" aria-controls="info-emoji-picker" :disabled="sending" @click="showEmoji = !showEmoji">☺ 表情</button>
        <span class="info-discussion-note">{{ draft.length }} / 1000</span>
        <button type="submit" class="info-action info-comment-submit" :disabled="sending || loading || !draft.trim()">{{ sending ? '发送中…' : (replyTarget ? '发送回复' : '发表留言') }}</button>
      </div>
      <div v-if="showEmoji" id="info-emoji-picker" class="info-emoji-picker" aria-label="选择表情">
        <button v-for="emoji in emojis" :key="emoji" type="button" :aria-label="`插入表情 ${emoji}`" @click="insertEmoji(emoji)">{{ emoji }}</button>
      </div>
      <p v-if="actionError" role="alert" class="info-discussion-error">{{ actionError }}</p>
      <p v-if="success" class="info-discussion-note" role="status">{{ success }}</p>
    </form>
    <p v-if="commentsError" role="alert" class="info-discussion-error">{{ commentsError }} <button type="button" class="info-action" @click="loadComments()">重试</button></p>
    <p v-if="loading && !comments.length" class="info-discussion-note">正在加载留言…</p>
    <p v-else-if="!comments.length && !commentsError" class="info-discussion-note">暂无留言，欢迎分享你的想法。</p>
    <div class="info-comment-list" :aria-busy="loading">
      <InfoComment v-for="comment in comments" :key="comment.id" :comment="comment" :liking="commentLiking.has(comment.id)" @reply="reply" @like="likeComment">
        <template v-if="comment.reply_count">
          <button type="button" class="info-action info-replies-toggle" :aria-expanded="!!threads[comment.id]?.open" @click="toggleThread(comment)">
            {{ threads[comment.id]?.open ? '收起回复' : `查看回复（${comment.reply_count}）` }}
          </button>
          <div v-if="threads[comment.id]?.open" class="info-replies">
            <InfoComment v-for="item in threads[comment.id].items" :key="item.id" :comment="item" :liking="commentLiking.has(item.id)" @reply="reply" @like="likeComment" />
            <p v-if="threads[comment.id].error" role="alert" class="info-discussion-error">{{ threads[comment.id].error }}</p>
            <button v-if="threads[comment.id].items.length < comment.reply_count || threads[comment.id].error" type="button" class="info-action" :disabled="threads[comment.id].loading" @click="loadReplies(comment.id, threads[comment.id].page + 1)">
              {{ threads[comment.id].loading ? '加载中…' : '加载更多回复' }}
            </button>
          </div>
        </template>
      </InfoComment>
    </div>
    <button v-if="comments.length < total" type="button" class="info-action" :disabled="loading" @click="loadComments(page + 1)">{{ loading ? '加载中…' : '加载更多留言' }}</button>
    </template>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { infoApi } from '@/shared/api'
import InfoComment from './InfoComment.vue'

const props = defineProps({ postId: { type: [String, Number], required: true }, interactionEnabled: { type: Boolean, default: true } })
const stats = ref(null), statsError = ref(''), postLiking = ref(false)
const disabledByServer = ref(false)
const enabled = computed(() => props.interactionEnabled && stats.value?.interaction_enabled !== false && !disabledByServer.value)
const comments = ref([]), total = ref(0), page = ref(0), loading = ref(false), commentsError = ref('')
const threads = ref({}), commentLiking = ref(new Set())
const draft = ref(''), replyTarget = ref(null), sending = ref(false), actionError = ref(''), success = ref('')
const textarea = ref(null), showEmoji = ref(false)
const emojis = ['😀', '😊', '😂', '🥰', '😎', '🤔', '😢', '🙏', '👍', '👏', '💪', '🎉', '❤️', '🌹', '☀️', '✅']

function interactionClosed(error) {
  if (error.code !== 'INFO_INTERACTION_DISABLED') return false
  disabledByServer.value = true
  return true
}

async function loadStats() {
  statsError.value = ''
  try { stats.value = await infoApi.read(props.postId) }
  catch (e) { statsError.value = e.message || '阅读信息加载失败' }
}
async function loadComments(nextPage = 1) {
  if (!enabled.value || loading.value) return
  loading.value = true; commentsError.value = ''
  try {
    const data = await infoApi.comments(props.postId, { page: nextPage, page_size: 20 })
    comments.value = nextPage === 1 ? data.results : [...comments.value, ...data.results.filter(row => !comments.value.some(old => old.id === row.id))]
    total.value = data.count; page.value = nextPage
  } catch (e) { if (!interactionClosed(e)) commentsError.value = e.message || '留言加载失败' }
  finally { loading.value = false }
}
async function loadReplies(rootId, nextPage = 1) {
  if (!threads.value[rootId]) threads.value[rootId] = { open: true, items: [], page: 0, loading: false, error: '' }
  const thread = threads.value[rootId]
  if (thread.loading) return
  thread.open = true; thread.loading = true; thread.error = ''
  try {
    const data = await infoApi.comments(props.postId, { thread_id: rootId, page: nextPage, page_size: 20 })
    thread.items = nextPage === 1 ? data.results : [...thread.items, ...data.results.filter(row => !thread.items.some(old => old.id === row.id))]
    thread.page = nextPage
  } catch (e) { if (!interactionClosed(e)) thread.error = e.message || '回复加载失败' }
  finally { thread.loading = false }
}
function toggleThread(comment) {
  const thread = threads.value[comment.id]
  if (thread?.open) thread.open = false
  else loadReplies(comment.id)
}
async function likePost() {
  if (!stats.value || postLiking.value) return
  postLiking.value = true; actionError.value = ''
  try { stats.value = await infoApi.like(props.postId, !stats.value.liked) }
  catch (e) { if (!interactionClosed(e)) actionError.value = e.message || '点赞失败，请重试' }
  finally { postLiking.value = false }
}
async function likeComment(comment) {
  if (commentLiking.value.has(comment.id)) return
  commentLiking.value.add(comment.id); actionError.value = ''
  try { Object.assign(comment, await infoApi.likeComment(props.postId, comment.id, !comment.liked)) }
  catch (e) { if (!interactionClosed(e)) actionError.value = e.message || '点赞失败，请重试' }
  finally { commentLiking.value.delete(comment.id) }
}
async function reply(comment) {
  replyTarget.value = comment; success.value = ''; actionError.value = ''
  await nextTick(); textarea.value?.focus(); textarea.value?.scrollIntoView?.({ block: 'center', behavior: 'smooth' })
}
async function insertEmoji(emoji) {
  if (sending.value) return
  const input = textarea.value, start = input?.selectionStart ?? draft.value.length, end = input?.selectionEnd ?? start
  const value = draft.value.slice(0, start) + emoji + draft.value.slice(end)
  if (value.length > 1000) return
  draft.value = value
  await nextTick(); input?.focus(); input?.setSelectionRange(start + emoji.length, start + emoji.length)
}
async function submit() {
  if (sending.value || loading.value || !draft.value.trim()) return
  sending.value = true; actionError.value = ''; success.value = ''
  const target = replyTarget.value
  const targetRoot = target && comments.value.find(row => row.id === (target.root_id || target.id))
  try {
    const data = await infoApi.comment(props.postId, draft.value.trim(), target?.id ?? null)
    stats.value = data.engagement; draft.value = ''; replyTarget.value = null; showEmoji.value = false
    success.value = target ? '回复已发表' : '留言已发表'
    await loadComments()
    if (target) {
      const rootId = target.root_id || target.id
      // 根留言可能在后续分页，仍保留已加载的线程入口，方便查看刚发表的回复。
      if (!comments.value.some(row => row.id === rootId)) {
        if (targetRoot) comments.value.push({ ...targetRoot, reply_count: targetRoot.reply_count + 1 })
      }
      await loadReplies(rootId)
    }
  } catch (e) { if (!interactionClosed(e)) actionError.value = e.message || '发表失败，留言已保留，请重试' }
  finally { sending.value = false }
}
onMounted(async () => { await loadStats(); await loadComments() })
</script>
