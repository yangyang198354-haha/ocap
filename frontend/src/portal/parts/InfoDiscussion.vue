<template>
  <section v-if="enabled" class="info-discussion" :class="{ 'mobile-discussion':mobile }" aria-labelledby="info-discussion-title">
    <div v-if="mobile || stats" class="info-engagement" aria-live="polite">
      <button v-if="mobile" class="compose" @click="openEditor">{{ draft ? '继续编辑' : replyTarget ? '继续回复' : '写留言…' }}</button>
      <template v-if="stats || mobile">
        <span v-if="!mobile">阅读 {{ stats.read_count }}</span>
        <button type="button" class="info-action info-post-like" :aria-pressed="!!stats?.liked" :disabled="!stats || postLiking" @click="likePost">
          {{ stats?.liked ? '已点赞' : '点赞' }} {{ stats?.like_count ?? '' }}
        </button>
        <span v-if="!mobile">留言与回复 {{ stats.comment_count }}</span>
      </template>
      <button v-if="mobile" class="jump" @click="jump">留言 {{ stats?.comment_count ?? total }}</button>
      <p v-if="mobile && !editing && (actionError || success)" role="status" class="feedback">{{ actionError || success }}</p>
    </div>
    <p v-if="statsError" role="alert" class="info-discussion-error">
      {{ statsError }} <button type="button" class="info-action" @click="loadStats">重试</button>
    </p>
    <p v-else-if="!stats" class="info-discussion-note">正在加载阅读信息…</p>
    <h2 id="info-discussion-title" ref="heading" tabindex="-1">留言 <small v-if="mobile && stats">阅读 {{ stats.read_count }} · 留言与回复 {{ stats.comment_count }}</small></h2>
    <component :is="mobile ? InfoSheet : 'div'" v-if="!mobile || editing" :title="mobile ? (replyTarget ? '写回复' : '写留言') : undefined" @dismiss="closeEditor">
      <form class="info-comment-form" @submit.prevent="submit">
        <div v-if="replyTarget" class="info-reply-target">
          回复 {{ replyTarget.author.name }}
          <button type="button" class="info-action" :disabled="sending" @click="replyTarget = null">取消回复</button>
        </div>
        <label :class="{ 'sr-only':mobile }" for="info-comment-draft">{{ replyTarget ? '写下你的回复' : '写下你的留言' }}</label>
        <textarea id="info-comment-draft" ref="textarea" :autofocus="mobile" v-model="draft" rows="3" maxlength="1000" :disabled="sending"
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
    </component>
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
  </section>
</template>

<script setup>
import { computed, inject, nextTick, onMounted, ref, watch } from 'vue'
import { infoApi } from '@/shared/api'
import InfoSheet from './InfoSheet.vue'
import InfoComment from './InfoComment.vue'

const props = defineProps({ mobile:Boolean, postId: { type: [String, Number], required: true }, interactionEnabled: { type: Boolean, default: true } })
const stats = ref(null), statsError = ref(''), postLiking = ref(false)
const disabledByServer = ref(false)
const enabled = computed(() => props.interactionEnabled && stats.value?.interaction_enabled !== false && !disabledByServer.value)
const comments = ref([]), total = ref(0), page = ref(0), loading = ref(false), commentsError = ref('')
const threads = ref({}), commentLiking = ref(new Set())
const draft = ref(''), replyTarget = ref(null), sending = ref(false), actionError = ref(''), success = ref('')
const textarea = ref(null), showEmoji = ref(false)
const emojis = ['😀', '😊', '😂', '🥰', '😎', '🤔', '😢', '🙏', '👍', '👏', '💪', '🎉', '❤️', '🌹', '☀️', '✅']

const engagement = inject('infoEngagement', null)
watch(stats, value => {
  if (value && engagement && props.mobile) engagement.value = { id:props.postId, stats:value }
})
const editing = ref(false)
watch([actionError, success, editing], (_, previous, cleanup) => {
  if (!props.mobile || editing.value || (!actionError.value && !success.value)) return
  const timer = setTimeout(() => { actionError.value = ''; success.value = '' }, 3500)
  cleanup(() => clearTimeout(timer))
})
const heading = ref(null)
function jump() {
  heading.value?.focus({ preventScroll:true })
  heading.value?.scrollIntoView?.({ block:'start' })
}
function closeEditor() {
  if (sending.value) return
  editing.value = false
  showEmoji.value = false
  if (!draft.value) replyTarget.value = null
}
async function openEditor() {
  editing.value = true
  success.value = ''; actionError.value = ''
  await nextTick()
  textarea.value?.focus()
}
function interactionClosed(error) {
  if (error.code !== 'INFO_INTERACTION_DISABLED') return false
  disabledByServer.value = true
  return true
}

async function loadStats() {
  statsError.value = ''
  try { stats.value = await infoApi.read(props.postId) }
  catch (e) { if (!interactionClosed(e)) statsError.value = e.message || '阅读信息加载失败' }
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
  if (sending.value) return
  replyTarget.value = comment; success.value = ''; actionError.value = ''
  if (props.mobile) return openEditor()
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
    editing.value = false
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

<style scoped>
.mobile-discussion h2 { margin:0 0 12px; scroll-margin-top:68px; display:flex; justify-content:space-between; align-items:center }
.mobile-discussion small { font-size:13px; color:var(--reader-muted); font-weight:400 }
.mobile-discussion .info-engagement {
  position:fixed; z-index:100; inset:auto 0 0; gap:6px; flex-wrap:nowrap; padding:8px 12px calc(8px + env(safe-area-inset-bottom));
  border-top:1px solid var(--line); background:var(--surface);
}
.mobile-discussion .info-engagement button {
  min-height:44px; border:0; color:var(--text); border-radius:var(--radius-btn); background:none; padding:0 8px; font-size:14px;
}
.mobile-discussion .info-engagement .compose { flex:1; text-align:left; padding-left:14px; background:var(--tint); color:var(--accent-text) }
.mobile-discussion .info-engagement [aria-pressed=true] { color:var(--accent-text); font-weight:700 }
.feedback { position:absolute; bottom:100%; margin:0; left:0; right:0; padding:7px; text-align:center; background:var(--surface); color:var(--text) }
.mobile-discussion .info-comment-form { padding:4px 0 0 }
.mobile-discussion textarea { font-size:16px }
.mobile-discussion .info-comment-toolbar { gap:6px }
.mobile-discussion .info-comment-toolbar button { padding:0 8px; min-height:44px }
</style>
