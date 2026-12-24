<template>
  <view class="card">
    <view v-if="enabled" class="discussion-bar">
      <button class="bar-action write-entry" @click="compose">写留言…</button>
      <button class="bar-action" :disabled="!stats || postLiking" :class="{ liked: stats?.liked }" @click="likePost">{{ stats?.liked ? '已点赞' : '点赞' }} {{ stats?.like_count ?? '' }}</button>
      <button class="bar-action" @click="toComments">留言 {{ stats?.comment_count ?? '' }}</button>
    </view>
    <view class="row" v-if="stats">
      <text>阅读 {{ stats.read_count }}</text>
      <text v-if="enabled">留言与回复 {{ stats.comment_count }}</text>
    </view>
    <view v-else-if="statsError">{{ statsError }} <text class="link" @click="loadStats">重试</text></view>
    <view v-else class="muted">正在加载阅读信息…</view>
    <template v-if="enabled">
    <view v-if="editing" class="composer-shade" @click="dismiss">
      <view class="composer" @click.stop>
        <view class="row"><text class="title">{{ replyTarget ? '发表回复' : '写留言' }}</text><text class="link" @click="dismiss">关闭</text></view>
        <view v-if="replyTarget" class="row">
          <text>回复 {{ replyTarget.author?.name }}</text>
          <text class="link" @click="replyTarget = null">取消回复</text>
        </view>
        <textarea v-model="draft" class="field comment-draft" maxlength="1000" :focus="focused"
          :disabled="sending" placeholder="友善交流，支持表情，最多 1000 字" @blur="focused = false" />
        <view class="row mt-16">
          <button class="btn btn--compact btn--secondary" :disabled="sending" @click="showEmoji = !showEmoji">☺ 表情</button>
          <text class="muted">{{ draft.length }} / 1000</text>
          <button class="btn btn--compact" :disabled="sending || loading || !draft.trim()" @click="submit">{{ sending ? '发送中…' : (replyTarget ? '发送回复' : '发表留言') }}</button>
        </view>
        <view v-if="showEmoji" class="row mt-16">
          <button v-for="emoji in emojis" :key="emoji" class="btn btn--compact btn--secondary" @click="insertEmoji(emoji)">{{ emoji }}</button>
        </view>
        <view v-if="actionError" class="muted mt-16">{{ actionError }}</view>
      </view>
    </view>
    <view v-if="!editing && (actionError || success)" class="muted mt-16">{{ actionError || success }}</view>
    <view v-if="commentsError" class="muted mt-16">{{ commentsError }} <text class="link" @click="loadComments()">重试</text></view>
    <view v-if="loading && !comments.length" class="muted mt-16">正在加载留言…</view>
    <view v-else-if="!comments.length && !commentsError" class="muted mt-16">暂无留言，欢迎分享你的想法。</view>
    <view v-for="comment in comments" :key="comment.id" class="list-item">
      <CommentItem :comment="comment" :liking="commentLiking.has(comment.id)" @reply="reply" @like="likeComment" />
      <button v-if="comment.reply_count" class="btn btn--compact btn--secondary mt-16" @click="toggleThread(comment)">
        {{ threads[comment.id]?.open ? '收起回复' : '查看回复（' + comment.reply_count + '）' }}
      </button>
      <view v-if="threads[comment.id]?.open" class="reply-list">
        <CommentItem v-for="row in threads[comment.id].items" :key="row.id" :comment="row" :liking="commentLiking.has(row.id)" @reply="reply" @like="likeComment" />
        <view v-if="threads[comment.id].error" class="muted">{{ threads[comment.id].error }}</view>
        <button v-if="threads[comment.id].items.length < comment.reply_count || threads[comment.id].error"
          class="btn btn--compact btn--secondary mt-16" :disabled="threads[comment.id].loading" @click="loadReplies(comment.id, threads[comment.id].page + 1)">
          {{ threads[comment.id].loading ? '加载中…' : '加载更多回复' }}
        </button>
      </view>
    </view>
    <button v-if="comments.length < total" class="btn btn--compact btn--secondary mt-16" :disabled="loading" @click="loadComments(page + 1)">加载更多留言</button>
    </template>
  </view>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/utils/api'
import CommentItem from './InfoCommentItem.vue'

const props = defineProps({ postId: { type: [String, Number], required: true }, interactionEnabled: { type: Boolean, default: true } })
const emit = defineEmits(['interaction-closed'])
const stats = ref(null), statsError = ref(''), postLiking = ref(false)
const enabled = computed(() => props.interactionEnabled && stats.value?.interaction_enabled !== false)
const comments = ref([]), total = ref(0), page = ref(0), loading = ref(false), commentsError = ref('')
const threads = ref({}), commentLiking = ref(new Set())
const draft = ref(''), replyTarget = ref(null), sending = ref(false), actionError = ref(''), success = ref('')
const focused = ref(false), showEmoji = ref(false)
const editing = ref(false)
watch(stats, value => {
  if (!value) return
  if (value.interaction_enabled === false) emit('interaction-closed')
  uni.$emit?.('info:read', { id: props.postId, stats: value })
})
function interactionClosed(error) {
  if (error.code !== 'INFO_INTERACTION_DISABLED') return false
  emit('interaction-closed')
  if (stats.value) stats.value = { read_count: stats.value.read_count, interaction_enabled: false }
  return true
}
function toComments() {
  uni.pageScrollTo?.({ selector: '#article-comments', duration: 200 })
}
function compose() {
  actionError.value = ''
  editing.value = focused.value = true
}
function dismiss() {
  if (sending.value) return
  editing.value = focused.value = showEmoji.value = false
}
const emojis = ['😀', '😊', '😂', '🥰', '😎', '🤔', '😢', '🙏', '👍', '👏', '💪', '🎉', '❤️', '🌹', '☀️', '✅']

async function loadStats() {
  statsError.value = ''
  try { stats.value = await api.infoRead(props.postId) }
  catch (e) { statsError.value = e.message || '阅读信息加载失败' }
}
async function loadComments(nextPage = 1) {
  if (!enabled.value || loading.value) return
  loading.value = true; commentsError.value = ''
  try {
    const data = await api.infoComments(props.postId, { page: nextPage, page_size: 20 })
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
    const data = await api.infoComments(props.postId, { thread_id: rootId, page: nextPage, page_size: 20 })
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
  try { stats.value = await api.infoLike(props.postId, !stats.value.liked) }
  catch (e) { if (!interactionClosed(e)) actionError.value = e.message || '点赞失败，请重试' }
  finally { postLiking.value = false }
}
async function likeComment(comment) {
  if (commentLiking.value.has(comment.id)) return
  commentLiking.value.add(comment.id); actionError.value = ''
  try { Object.assign(comment, await api.infoLikeComment(props.postId, comment.id, !comment.liked)) }
  catch (e) { if (!interactionClosed(e)) actionError.value = e.message || '点赞失败，请重试' }
  finally { commentLiking.value.delete(comment.id) }
}
function reply(comment) {
  replyTarget.value = comment
  success.value = actionError.value = ''
  compose()
}
function insertEmoji(emoji) {
  if (sending.value || draft.value.length + emoji.length > 1000) return
  draft.value += emoji
  focused.value = true
}
async function submit() {
  if (sending.value || loading.value || !draft.value.trim()) return
  sending.value = true; actionError.value = ''; success.value = ''
  const target = replyTarget.value
  const targetRoot = target && comments.value.find(row => row.id === (target.root_id || target.id))
  try {
    const data = await api.infoComment(props.postId, draft.value.trim(), target?.id ?? null)
    stats.value = data.engagement; draft.value = ''; replyTarget.value = null; showEmoji.value = false
    editing.value = focused.value = false
    success.value = target ? '回复已发表' : '留言已发表'
    uni.showToast({ title: success.value, icon: 'none' })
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
.discussion-bar { display:flex; align-items:center; gap:6px; position:fixed; bottom:0; left:0; right:0; padding:10px 12px calc(10px + env(safe-area-inset-bottom)); border-top:1px solid var(--line); background:var(--overlay); z-index:25 }
.discussion-bar .bar-action { margin:0; padding:0 6px; min-height:38px; font-size:13px; line-height:38px; color:var(--muted); background:transparent; border:0; box-shadow:none }
.discussion-bar .bar-action::after { border:0 }
.discussion-bar .write-entry { flex:1; text-align:left; padding-left:12px; background:var(--welcome-tint); border-radius:var(--radius-md) }
.discussion-bar .liked { color:var(--accent-text) }
.composer-shade { position:fixed; inset:0; z-index:45; display:flex; align-items:flex-end; background:var(--dialog-backdrop) }
.composer { width:100%; max-height:78vh; overflow:auto; box-sizing:border-box; background:var(--overlay); padding:16px 14px calc(16px + env(safe-area-inset-bottom)); border-radius:var(--radius-lg) var(--radius-lg) 0 0 }
.composer .row { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:6px }
.comment-draft { width: 100%; min-height: 100px; height: auto; margin: 8px 0; }
.reply-list { margin: 8px 0 0 12px; padding-left: 12px; border-left: 1px solid var(--line); }
</style>
