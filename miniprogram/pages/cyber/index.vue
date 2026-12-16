<template>
  <ThemeRoot><view class="chat">
    <view class="page-head row">
      <view><view class="page-title">和赛博聊聊</view><view class="page-desc">你的小区知识助手</view></view>
      <button class="btn btn--compact btn--secondary" aria-label="展开对话列表" @click="showSessions = !showSessions">本页会话</button>
    </view>
    <view v-if="showSessions" class="card">
      <view class="title">对话空间</view>
      <button class="btn btn--compact" :disabled="busy || recording || !capability.eligible" @click="newSession">开启新对话</button>
      <button v-for="session in sessions" :key="session.id" class="btn btn--compact btn--secondary mt-16"
        :disabled="busy || recording" @click="openSession(session.id)">{{ session.title || '新对话' }}</button>
    </view>
    <view class="card conversation">
    <view v-if="!capability.eligible" class="muted">绑定手机号并完成有效业主或同住人认证后，即可向赛博提问。</view>
    <view v-if="!history.length && !activeTurn" class="chat-welcome">
      <view class="muted">你好，红枫岭的邻居</view>
      <view class="title">关于小区，问问赛博</view>
      <view class="muted">从小区的前世今生，到信息公开与物业事务。把你关心的问题交给我，我们一起找答案。</view>
    </view>
    <button v-if="before" :disabled="loadingOlder" @click="loadOlder">{{ loadingOlder ? '正在加载…' : '加载更早消息' }}</button>
    <view v-if="historyError">{{ historyError }}</view>
    <view v-for="turn in history" :id="'cyber-turn-' + turn.id" :key="turn.id" class="list-item"><view class="chat-question">{{ turn.question }}</view><text selectable>{{ turn.text }}</text><view>{{ turn.unavailable ? '资料已失效' : turn.status || outcomes[turn.outcome] || turnStates[turn.state] }}</view>
      <button @click="turn.processOpen = !turn.processOpen">处理过程</button><view v-if="turn.processOpen"><view v-for="step in turn.process?.events || []" :key="step.key">{{ step.title }} · {{ step.elapsed_ms }} ms</view><view v-if="!turn.process?.available">历史记录缺少过程详情</view><text selectable>诊断编号：{{ turn.id }}</text></view>
      <view v-for="(source,index) in turn.sources || []" :key="index">来源 {{ source.source_id }} · {{ source.locator }} {{ source.article || '' }}{{ source.images && source.images.length ? ' OCR' : '' }} · {{ source.source_date || '时间未知' }}</view>
      <view class="row mt-16">
        <button v-if="turn.text" class="btn btn--compact btn--secondary" @click="copy(turn.text)">复制回答</button>
        <button class="btn btn--compact btn--secondary" @click="copy(String(turn.id))">复制诊断编号</button>
        <button class="btn btn--compact btn--secondary" :disabled="busy" @click="edit(turn.question)">重新编辑</button>
      </view>
    </view>
    <view v-if="activeTurn" class="chat-question">{{ activeTurn.question }}</view><view>{{ state }}</view>
    <view v-if="draft" class="muted">草稿生成中，复核后可能调整</view>
    <text :selectable="!draft">{{ draft || answer }}</text>
    <view v-if="activeTurn?.process"><button @click="activeTurn.processOpen = !(activeTurn.processOpen ?? busy)">处理过程</button><view v-if="activeTurn.processOpen ?? (busy || activeTurn.state === 'FAILED')"><view v-for="step in activeTurn.process.events" :key="step.key">{{ step.title }} · {{ step.elapsed_ms }} ms</view><text selectable>诊断编号：{{ activeTurn.id }}</text></view></view>
    <view v-for="(source,index) in sources" :key="index">来源 {{ source.source_id }} · {{ source.locator }} {{ source.article || '' }}{{ source.images && source.images.length ? ' OCR' : '' }} · {{ source.source_date || '时间未知' }}</view>
    <view v-if="activeTurn && !busy" class="row mt-16">
      <button v-if="answer" class="btn btn--compact btn--secondary" @click="copy(answer)">复制回答</button>
      <button class="btn btn--compact btn--secondary" @click="copy(String(activeTurn.id))">复制诊断编号</button>
      <button class="btn btn--compact btn--secondary" @click="edit(activeTurn.question)">重新编辑</button>
    </view>
    </view>
    <view class="card composer">
      <textarea id="question" v-model="question" :maxlength="2000" class="field" placeholder="向赛博提问…" />
      <view class="row mt-16">
        <button class="btn btn--compact btn--secondary" :disabled="busy || !capability.eligible" @click="record">{{ recording ? '停止录音并提问' : '语音输入' }}</button>
        <button v-if="busy" class="btn btn--compact btn--danger" @click="cancel">停止回答</button>
        <button v-else class="btn btn--compact" :disabled="!capability.eligible || !question.trim()" @click="send">发送</button>
      </view>
      <view class="muted mt-16">{{ recording ? '正在录音，最长 60 秒' : '回答请结合原始资料核实' }}</view>
    </view>
  </view></ThemeRoot>
</template>
<script setup>
import { ref, nextTick, onBeforeUnmount } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api, cyberTranscribe } from '@/utils/api'
import { streamAnswer } from '@/utils/cyberStream'
import {createProcessState,reduceProcess,restoreProcess} from '@/utils/cyberProcess'
const capability = ref({}), question = ref(''), answer = ref(''), state = ref(''), busy = ref(false), recording = ref(false), sources = ref([]), history = ref([])
const activeTurn = ref(null)
const draft = ref('')
const before = ref(null), loadingOlder = ref(false), historyError = ref('')
const showSessions = ref(false)
const sessions = ref([])
let sessionId = null
const outcomes = { ANSWERED: '已完成', NO_EVIDENCE: '证据不足', PARTIAL_FAILURE: '部分失败', CLARIFY: '需要补充信息', REJECTED: '回答不可用' }
const turnStates = { QUEUED: '等待处理', RUNNING: '处理中', COMPLETE: '已完成', CANCELLED: '已停止，回答未完成', FAILED: '回答未完成', DISCONNECTED: '连接中断' }
const stages = { route: '识别查询目的', plan: '安排查询任务', retrieve: '查询证据', expert: '生成专家答复', fuse: '汇总证据', review: '审核答复' }
const cacheKey = () => capability.value.user_id ? `ocap_cyber_current:${capability.value.user_id}` : null
function remember(request, cursor = 0) {
  const key = cacheKey()
  if (!key || !sessionId) return
  uni.setStorageSync(key, { session: sessionId, question: request?.id || null, cursor })
  const entry = sessions.value.find(row => row.id === sessionId)
  const title = request?.turn?.question || activeTurn.value?.question
  if (!entry || (!entry.title && title)) {
    sessions.value = [{ id: sessionId, title: title?.slice(0, 40) || '' }, ...sessions.value.filter(row => row.id !== sessionId)].slice(0, 20)
    uni.setStorageSync(key + ':sessions', sessions.value)
  }
}
function archiveTurn() {
  if (!activeTurn.value) return
  const turn = { ...activeTurn.value, text: answer.value, sources: sources.value.map(source => ({ ...source })), status: state.value }
  const index = history.value.findIndex(item => item.id === turn.id)
  if (index < 0) history.value.push(turn)
  else history.value[index] = turn
  activeTurn.value = null
}
async function newSession() { if (busy.value || recording.value) return; busy.value = true; try { const row = await api.cyberCreateSession(); sessionId = row.id; before.value = null; historyError.value = ''; history.value = []; activeTurn.value = null; question.value = ''; answer.value = ''; sources.value = []; state.value = ''; remember(null) } catch (error) { state.value = error.message } finally { busy.value = false } }
function measureTurn(id) {
  if (!id || !uni.createSelectorQuery) return Promise.resolve(null)
  return new Promise(resolve => {
    const query = uni.createSelectorQuery()
    query.select('#cyber-turn-' + id).boundingClientRect()
    query.selectViewport().scrollOffset()
    query.exec(([rect, viewport]) => resolve(rect && viewport ? { top: rect.top, scrollTop: viewport.scrollTop } : null))
  })
}
async function loadOlder() {
  if (!before.value || loadingOlder.value) return
  const session = sessionId
  loadingOlder.value = true
  historyError.value = ''
  try {
    const data = await api.cyberSession(session, { before: before.value })
    if (leaving || sessionId !== session) return
    const existing = new Set(history.value.map(turn => turn.id))
    existing.add(activeTurn.value?.id)
    const anchorId = history.value[0]?.id
    const anchor = await measureTurn(anchorId)
    if (leaving || sessionId !== session) return
    history.value.unshift(...[...data.messages].reverse().filter(turn => !existing.has(turn.id)).map(turn=>({...turn,process:restoreProcess(turn.process,turn.id)})))
    before.value = data.next_before || null
    await nextTick()
    if (anchor) {
      const position = await measureTurn(anchorId)
      if (position && !leaving && sessionId === session) {
        uni.pageScrollTo({ scrollTop: position.scrollTop + position.top - anchor.top, duration: 0 })
      }
    }
  } catch (error) {
    if (!leaving && sessionId === session) historyError.value = error.message || '无法加载更早消息'
  } finally {
    loadingOlder.value = false
  }
}
async function restore(selected) {
  const key = cacheKey()
  if (!key) return
  for (const stored of uni.getStorageInfoSync?.().keys || []) {
    if (stored.startsWith('ocap_cyber_current:') && stored !== key && stored !== key + ':sessions') uni.removeStorageSync(stored)
  }
  sessions.value = uni.getStorageSync(key + ':sessions') || []
  const saved = selected ? { session: selected } : uni.getStorageSync(key)
  if (!saved?.session) return
  try {
    const data = await api.cyberSession(saved.session)
    if (leaving) return
    sessionId = data.id
    if (selected) remember(null)
    before.value = data.next_before || null
    const turns = [...data.messages].reverse().map(turn=>({...turn,process:restoreProcess(turn.process,turn.id)}))
    const running = turns.find(turn => ['QUEUED', 'RUNNING'].includes(turn.state))
    history.value = turns.filter(turn => turn !== running)
    activeTurn.value = null; answer.value = ''; sources.value = []; state.value = ''
    if (running) {
      activeTurn.value = { ...running }
      answer.value = running.text || ''; sources.value = running.sources || []; busy.value = true
      const request = { cancelled: false, id: running.id, stream: null, turn: activeTurn.value }; current = request
      try { await receive(request, running.last_seq || 0) } catch (error) { if (!request.cancelled && current === request) { request.turn.state = 'FAILED'; state.value = `未完成：${error.message}` } } finally { if (current === request) { busy.value = false; current = null } }
    }
  } catch (error) {
    if ([404, 410].includes(error.status)) {
      sessions.value = sessions.value.filter(row => row.id !== saved.session)
      uni.setStorageSync(key + ':sessions', sessions.value)
      if (!selected || selected === sessionId) uni.removeStorageSync(key)
    }
    state.value = error.message
  }
}
function openSession(id) {
  if (busy.value || recording.value || id === sessionId) return
  showSessions.value = false
  return restore(id)
}
function copy(value) {
  uni.setClipboardData({ data: value })
}
function edit(value) {
  question.value = value || ''
  uni.pageScrollTo?.({ selector: '#question', duration: 180 })
}
async function receive(request, after = 0) {
  request.turn.process ||= createProcessState(request.id)
  request.stream = streamAnswer(request.id, event => {
    if (leaving || request.cancelled || current !== request) return
    remember(request, event.seq)
    request.turn.process=reduceProcess(request.turn.process,event)
    if (event.type === 'progress') { request.turn.state = 'RUNNING'; state.value = stages[event.data.stage] || '处理中' }
    if (event.type === 'draft') draft.value += event.data.text
    if (event.type === 'delta' || event.type === 'revision') {
      draft.value = ''
      answer.value = event.type === 'revision' ? event.data.text : answer.value + event.data.text
    }
    if (event.type === 'sources') sources.value = event.data.sources
    if (event.type === 'error') { request.turn.state = event.data.state || 'FAILED'; answer.value = ''; sources.value = []; request.turn.outcome = 'REJECTED' }
    if (event.type === 'done') { request.turn.state = event.data.state || 'COMPLETE'; request.turn.outcome = event.data.outcome || null; state.value = outcomes[event.data.outcome] || '已完成'; request.id = null; remember(null, event.seq) }
  }, undefined, after)
  try {
    await request.stream.promise
  } finally {
    if (current === request) draft.value = ''
  }
}
let current, recorder, leaving = false, voiceGeneration = 0, voiceRun
function requestId() { return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => { const r = Math.floor(Math.random() * 16); return (c === 'x' ? r : (r & 3) | 8).toString(16) }) }
onLoad(async () => { try { const result = await api.cyberCapabilities(); if (!leaving) { capability.value = result; if (result.eligible) await restore() } } catch (error) { if (!leaving) state.value = error.message } })
async function send() {
  if (leaving) return
  if (!question.value.trim() || busy.value || !capability.value.eligible) { state.value = '请输入问题'; return }
  const prompt = question.value.trim(), clientId = requestId()
  question.value = ''
  archiveTurn()
  activeTurn.value = { id: clientId, question: prompt, state: 'QUEUED', outcome: null }
  busy.value = true; answer.value = ''; sources.value = []; state.value = '回答中'
  voiceGeneration++
  if (recording.value) { recorder?.stop(); recording.value = false }
  const request = { cancelled: false, id: null, stream: null, turn: activeTurn.value }
  current = request
  try {
    const result = await api.cyberAsk({ question: prompt, session_id: sessionId || undefined, notice_version: capability.value.notice_version, client_request_id: clientId }); request.id = result.id
    request.turn.id = result.id
    if (leaving || request.cancelled || current !== request) { try { await api.cyberCancel(request.id) } catch {} return }
    sessionId = result.session_id || sessionId; remember(request)
    await receive(request)
  } catch (error) { if (!leaving && !request.cancelled && current === request) { request.turn.state = 'FAILED'; state.value = `未完成：${error.message}` } } finally { if (current === request) { busy.value = false; current = null } }
}
async function cancel() {
  const request = current
  if (!request) return
  request.cancelled = true; request.stream?.abort(); current = null; draft.value = ''
  if (request.turn.state !== 'COMPLETE') request.turn.state = 'CANCELLED'
  if(request.turn.process)request.turn.process={...request.turn.process,terminal:true,events:request.turn.process.events.map(row=>['RUNNING','WAITING','PENDING'].includes(row.status)?{...row,status:'CANCELLED',title:row.title.replace(/进行中|等待前序任务|待执行/g,'已停止')}:row)}
  if (!leaving) { busy.value = false; state.value = '已停止，回答未完成' }
  if (request.id) { try { await api.cyberCancel(request.id) } catch {} }
}
function record() {
  if (leaving) return
  try {
    if (!recorder) {
      recorder = uni.getRecorderManager()
      recorder.onError(error => { if (!leaving) { recording.value = false; state.value = `录音失败：${error.errMsg}` } })
      recorder.onStop(async result => {
        const run = voiceRun
        const valid = () => !leaving && run && run.generation === voiceGeneration
        if (!leaving) recording.value = false
        if (!valid()) return
        try {
          const output = await cyberTranscribe(result.tempFilePath, capability.value.notice_version)
          if (!valid()) return
          question.value = output.text; await send()
        } catch (error) { if (valid()) state.value = `语音失败：${error.message}` }
      })
    }
    if (recording.value) recorder.stop()
    else { voiceRun = { generation: ++voiceGeneration }; recorder.start({ duration: 59000, format: 'mp3' }); recording.value = true }
  } catch (error) { state.value = `录音失败：${error.message}` }
}
onBeforeUnmount(() => { leaving = true; voiceGeneration++; cancel(); if (recording.value) recorder?.stop() })
</script>

<style scoped>
.chat .page-head { justify-content: space-between; }
.chat-welcome { text-align: center; padding: 28px 8px; }
.chat-question { margin: 12px 0; padding: 10px 12px; background: var(--glass); border-radius: var(--radius-md); white-space: pre-wrap; }
.conversation text { white-space: pre-wrap; overflow-wrap: anywhere; }
.composer .field { width: 100%; height: auto; min-height: 60px; }
</style>
