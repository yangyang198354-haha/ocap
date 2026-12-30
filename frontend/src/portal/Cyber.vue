<template>
  <section class="cyber-workspace" aria-label="赛博宇宙冥想">
    <div v-if="disabledMode" class="charging-mode">
      <button class="charging-orb" aria-label="为赛博宇宙充能" @click="chargingOrb?.charge()"><CyberOrb ref="chargingOrb" /></button>
      <h1>赛博宇宙充能中</h1>
    </div>
    <template v-else>
    <aside class="chat-sidebar" :class="{ 'is-open': sidebarOpen }">
      <div class="sidebar-heading">历史冥想<button class="icon-button mobile-close" aria-label="关闭历史冥想" @click="sidebarOpen = false">×</button></div>
      <button class="new-chat" :disabled="locked" @click="newSession">＋ 新的冥想</button>
      <input v-model="search" class="session-search" type="search" aria-label="搜索历史冥想" placeholder="搜索历史冥想" />
      <p class="sidebar-caption">{{ shownSessions.length ? '最近冥想' : '未找到冥想记录' }}</p>
      <nav class="session-list" aria-label="冥想记录">
        <button v-for="item in shownSessions" :key="item.id" class="session-item" :class="{ selected: item.id === sessionId }" :disabled="locked" :aria-current="item.id === sessionId ? 'true' : undefined" @click="selectSession(item)">
          <UiIcon name="doc" /><span>{{ item.title }}</span><small>{{ item.messages.length / 2 }} 问</small>
        </button>
      </nav>
      <div class="sidebar-about"><div><strong>赛博红枫</strong><p>小区的记忆，散落在字里行间</p></div></div>
    </aside>
    <div class="chat-main">
      <header class="chat-header">
        <div class="header-identity">
          <button class="icon-button sidebar-toggle" aria-label="展开历史冥想" @click="sidebarOpen = !sidebarOpen"><UiIcon name="menu" /></button>
          <div><h1>{{ PORTAL_TITLES.cyber }}</h1><p>向星海发问，静候回音</p></div>
        </div>
        <span class="connection-status"><i :class="{ ready: capability.eligible }" />{{ loading ? '正在连接' : capability.eligible ? '可以开始冥想' : '暂不可开始冥想' }}</span>
      </header>
      <div ref="messageArea" :class="{ 'is-empty': !session.messages.length }" class="chat-messages" tabindex="0" aria-label="冥想内容" @scroll="trackScroll">
        <button v-if="session.before" class="older-turns" type="button" :disabled="session.loadingOlder" @click="loadOlder">{{ session.loadingOlder ? '正在加载…' : '加载更早消息' }}</button>
        <p v-if="session.historyError" class="chat-error" role="alert">{{ session.historyError }}</p>
        <div v-if="!session.messages.length" class="chat-welcome">
          <CyberOrb class="welcome-core" />
          <h2 class="cyber-greeting">在<span>赛博宇宙</span>，洞悉身边事</h2>
          <p>一笔支出，流向何处？一项决议，因何而起？<span>线索就藏在小区档案里。</span></p>
          <template v-if="capability.eligible">
            <div class="query-head">
              <strong><span aria-hidden="true">✦</span> 冥想灵感</strong>
              <button :disabled="!canCompose" @click="batch = (batch + 1) % inspirations.length">↻ 换一批</button>
            </div>
            <div class="query-grid" aria-live="polite">
              <button v-for="(item,i) in inspirations[batch]" :key="item" :disabled="!canCompose" @click="ask(item)">
                <UiIcon :name="marks[batch][i]" /><span aria-hidden="true">›</span>{{ item }}
              </button>
            </div>
          </template>
        </div>
        <article v-for="(message, index) in session.messages" :key="message.id" class="chat-message" :class="`message-${message.role}`">
          <div v-if="message.role === 'assistant'" class="assistant-avatar">
            <CyberOrb small :still="index !== session.messages.length - 1" :state="message.pending ? (message.text ? 'speaking' : 'thinking') : 'idle'" />
          </div>
          <div class="message-body">
            <div v-if="message.role === 'assistant'" class="assistant-content">
              <p v-if="(message.pending && !message.text) || ((message.status === interrupted || message.status.startsWith(incomplete)) && message.progress)" class="processing-status" role="status"><span v-if="message.pending" class="process-dot working" />{{ message.pending ? pendingStatus(message) : message.progress }}</p>
              <div v-if="message.thinkingBlocks?.length" class="thinking-stack">
                <details v-for="(block, index) in message.thinkingBlocks" :key="block.expert" class="thinking-details" :open="message.pending && !message.text">
                  <summary><span class="process-dot" :class="{ working: message.pending && !message.text }" />{{ thinkingLabels[block.expert] || '专家' }} · {{ message.thinkingDone ? (index === 0 ? `已深度思考（用时 ${message.thinkingSeconds || 1} 秒）` : '已深度思考') : '思考中…' }}</summary>
                  <p>{{ block.text }}</p>
                </details>
              </div>
              <details v-else-if="message.thinking" class="thinking-details" :open="message.pending && !message.text"><summary><span class="process-dot" :class="{ working: message.pending && !message.text }" />{{ message.thinkingDone ? `已深度思考（用时 ${message.thinkingSeconds || 1} 秒）` : '思考中…' }}</summary><p>{{ message.thinking }}</p></details>
              <p v-if="message.drafting" class="draft-note" role="status">主脑正在整理回应，内容可能调整</p>
              <div v-if="message.text || message.pending" class="answer-text"><span>{{ message.text }}</span><span v-if="message.pending && message.text" class="typing-cursor" aria-label="正在接收回应">▍</span></div>
              <details v-if="message.sources.length" class="source-details"><summary>参考资料 · {{ message.sources.length }}<span class="source-hint">点击展开</span></summary><div class="source-list"><router-link v-for="source in message.sources.filter(row => row.url)" :key="'link-' + source.source_id + (source.article || '')" :to="source.url" class="source-chip source-link"><UiIcon name="doc" /><span>{{ source.title || source.locator }}<small>{{ source.article || '' }}{{ source.images?.length ? ' OCR' : '' }} {{ source.source_date || '日期未标注' }}</small></span></router-link><span v-for="source in message.sources.filter(row => !row.url)" :key="'plain-' + source.source_id + (source.article || '')" class="source-chip"><UiIcon name="doc" /><span>{{ source.title || source.locator || '位置未标注' }}<small>{{ source.article || '' }}{{ source.images?.length ? ' OCR' : '' }} {{ source.source_date || '日期未标注' }}</small></span></span></div></details>
              <div v-if="!message.pending" class="message-actions"><span :class="{ incomplete: message.status !== '连接完成' }">{{ message.status }}</span><button v-if="message.text" @click="copyAnswer(message)"><UiIcon name="clipboard" />{{ message.copied ? '已复制' : '复制回应' }}</button><button v-if="message.serverQuestion && message.status !== '连接完成'" @click="copyDiagnostic(message.serverQuestion)">复制诊断编号</button><button v-if="message.status !== '连接完成'" :disabled="!canCompose" @click="question = message.question; inputArea?.focus()">重新编辑</button></div>
            </div><div v-else class="user-bubble">{{ message.text }}</div>
          </div>
        </article>
      </div>
      <footer class="composer-area">
        <button v-if="!followBottom && session.messages.length" class="jump-bottom" @click="followBottom = true; scrollBottom()">↓ 回到最新回复</button>
        <p v-if="!loading && !capability.eligible && !error" class="access-hint">绑定手机号并完成有效业主或同住人认证后，即可在赛博宇宙冥想。</p>
        <p v-if="error" class="chat-error" role="alert">{{ error }}<button v-if="!capability.eligible" @click="loadCapability">重试连接</button></p>
        <div v-if="capability.eligible && !session.messages.length" class="topic-bar">
          <button v-for="(item,i) in topics" :key="item.name" :disabled="!canCompose" @click="topic = item">
            <UiIcon :name="['calendar','wallet','ballot'][i]" />{{ item.name }}
          </button>
        </div>
        <el-drawer v-if="topic" :model-value="!!topic" :title="topic?.name" size="min(420px, 92vw)" append-to-body @close="topic = null">
          <button v-for="item in topic?.inquiries" :key="item" class="topic-question" :disabled="!canCompose" @click="ask(item)">{{ item }} ›</button>
        </el-drawer>
        <form class="composer" @submit.prevent="send">
          <textarea ref="inputArea" v-model="question" aria-label="问题" placeholder="此刻，你想探寻什么？" maxlength="2000" rows="2" :disabled="!canCompose" @keydown="onKeydown" />
          <div class="composer-toolbar"><div class="composer-tools"><button type="button" class="voice-button" :class="{ recording }" :disabled="!capability.eligible || busy || transcribing || loading" @click="record"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 10v2a7 7 0 0014 0v-2M12 19v3M8 22h8" /></svg>{{ recording ? '结束录音并连接' : transcribing ? '正在识别…' : '语音输入' }}</button><span class="input-count">{{ question.length }} / 2000</span></div>
            <button v-if="busy" type="button" class="send-button stop-button" @click="cancel"><span aria-hidden="true">■</span> 断开连接</button><button v-else type="submit" data-testid="send" class="send-button" :disabled="!canCompose || !question.trim()">连接 <span aria-hidden="true">↑</span></button>
          </div>
        </form>
        <div class="composer-note"><span>{{ recording ? '正在录音，最长 60 秒' : 'Enter 连接 · Shift + Enter 换行' }}</span><span>请结合原始资料核实主脑回应</span></div>
        <span class="sr-only" role="status">{{ busy ? pendingStatus(session.messages.at(-1)) : state }}</span>
      </footer>
    </div>
    </template>
  </section>
</template>
<script setup>
import { ref, computed, reactive, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { cyberApi } from '@/shared/api'
import { PORTAL_TITLES } from '@/layout/menus'
import { receiveResponse } from '@/shared/cyberStream'
import {createProcessState,reduceProcess,restoreProcess} from '@/shared/cyberProcess'
import { toWav } from '@/shared/cyberAudio'
import CyberOrb from './CyberOrb.vue'
import { inspirations, topics } from '../../../shared/cyberInspirations.mjs'
import UiIcon from './UiIcon.vue'
const capability = ref({}), loading = ref(true), question = ref(''), error = ref(''), state = ref('')
const chargingOrb = ref(null)
const disabledMode = computed(() => capability.value.enabled === false)
const busy = ref(false), recording = ref(false), transcribing = ref(false), sidebarOpen = ref(false)
const inputArea = ref(), messageArea = ref(), followBottom = ref(true)
let sequence = 0
const newSessionTitle = '新的冥想'
const makeSession = () => ({ id: ++sequence, serverId: null, title: newSessionTitle, messages: [], before: null, loadingOlder: false, historyError: '' })
const sessions = ref([makeSession()]), sessionId = ref(sessions.value[0].id)
const session = computed(() => sessions.value.find(item => item.id === sessionId.value))
const locked = computed(() => busy.value || recording.value || transcribing.value)
const canCompose = computed(() => !disabledMode.value && capability.value.eligible && !loading.value && !locked.value)
const batch = ref(0)
const search = ref('')
const topic = ref(null)
const shownSessions = computed(() => sessions.value.filter(item => item.title.includes(search.value.trim())))
const marks = [['doc', 'wallet', 'calendar'], ['bell', 'chart', 'task'], ['orbit', 'wallet', 'doc']]
function ask(text) {
  if (!canCompose.value) return
  topic.value = null
  question.value = text
  send()
}
let current, recorder, media, timer, leaving = false, voiceGeneration = 0
const outcomeLabels = { ANSWERED: '连接完成', NO_EVIDENCE: '证据不足', PARTIAL_FAILURE: '部分失败', CLARIFY: '主脑需要更多线索', REJECTED: '回答不可用' }
const interrupted = '连接中断，请稍后重连'
const incomplete = '回应未完成'
function failureStatus(code) {
  if (!code) return interrupted
  if (/^(OUTPUT_REJECTED(?:_|$)|PRIVACY_REJECTED$|PRIVACY_UNKNOWN_ENTITY$|CITATION_REJECTED$)/.test(code)) return incomplete + '，未通过核验'
  if (code === 'OUTPUT_REVIEW_SIZE') return incomplete + '，请缩小提问范围'
  if (/^(OUTPUT_REVIEW_FAILED|PRIVACY_DISCOVERY_FORMAT|PRIVACY_DISCOVERY_INCOMPLETE)$/.test(code)) return incomplete + '，核验服务异常'
  return incomplete
}
function pendingStatus(message) {
  if (message?.text) return '正在接收回应'
  return message?.progress || (message?.serverQuestion ? '主脑正在寻找线索' : '正在连接主脑')
}
const stages = { route: '识别查询目的', plan: '安排查询任务', retrieve: '正在查找小区档案', expert: '主脑正在整理回应', fuse: '汇总证据', review: '复核回应' }
const cacheKey = () => capability.value.user_id ? `ocap_cyber_current:${capability.value.user_id}` : null
function remember(active, request, seq = 0) { const key = cacheKey(); if (key && active.serverId) localStorage.setItem(key, JSON.stringify({ session: active.serverId, question: request?.id || null, cursor: seq })) }
function selectSession(item) { sessionId.value = item.id; sidebarOpen.value = false; remember(item, null) }
function toMessages(turn) {
  return [
    { id: ++sequence, role: 'user', text: turn.inquiry },
    { id: ++sequence, role: 'assistant', question: turn.inquiry, text: turn.text || '', sources: turn.sources || [], steps: [], process:restoreProcess(turn.process,turn.id), pending: false, status: turn.unavailable ? '资料已失效' : outcomeLabels[turn.outcome] || incomplete, serverQuestion: turn.id }
  ]
}
async function loadOlder() {
  const active = session.value
  if (!active.before || active.loadingOlder) return
  active.loadingOlder = true
  active.historyError = ''
  try {
    const data = await cyberApi.meditation(active.serverId, { before: active.before })
    if (leaving) return
    const existing = new Set(active.messages.map(message => message.serverQuestion))
    const area = session.value === active ? messageArea.value : null
    const anchor = area?.querySelector('.chat-message')
    const top = anchor?.getBoundingClientRect().top
    active.messages.unshift(...[...data.rounds].reverse().filter(turn => !existing.has(turn.id)).flatMap(toMessages))
    active.before = data.next_before || null
    await nextTick()
    if (anchor && session.value === active) {
      area.scrollTop += anchor.getBoundingClientRect().top - top
      trackScroll()
    }
  } catch (reason) {
    if (!leaving) active.historyError = reason.message || '无法加载更早消息'
  } finally {
    active.loadingOlder = false
  }
}
async function restoreSession() {
  const key = cacheKey()
  if (!key) return
  for (const stored of Object.keys(localStorage)) if (stored.startsWith('ocap_cyber_current:') && stored !== key) localStorage.removeItem(stored)
  let saved
  try { saved = JSON.parse(localStorage.getItem(key) || 'null') } catch { localStorage.removeItem(key) }
  if (!saved?.session) return
  try {
    const data = await cyberApi.meditation(saved.session)
    if (leaving) return
    const active = session.value
    active.serverId = data.id
    active.messages = [...data.rounds].reverse().flatMap(toMessages)
    active.before = data.next_before || null
    active.title = data.rounds.at(-1)?.inquiry.slice(0, 22) || newSessionTitle
    const running = data.rounds.find(turn => ['QUEUED', 'RUNNING'].includes(turn.state))
    if (running && !running.unavailable) {
      const message = active.messages.find(item => item.serverQuestion === running.id)
      await receive(active, message, running.id, running.last_seq || 0)
    }
    scrollBottom()
  } catch (reason) { if ([404, 410].includes(reason.status)) localStorage.removeItem(key); else error.value = reason.message }
}
const thinkingLabels = { community: '小区信息', public: '公开查询', finance: '财务专家', case: '案件', legal: '法律', risk: '风险', coordinator: '协调' }
async function receive(active, message, id, after = 0) {
  busy.value = true; message.pending = true
  message.thinkingBlocks ||= []
  const request = { controller: new AbortController(), cancelled: false, id, message, characters: Array.from(message.text || ''), shown: Array.from(message.text || '').length, typingTimer: null, thinkingBlocks: {}, thinkingChars: {}, thinkingShown: {}, thinkingTimer: null, drain: null }
  current = request
  try { await consume(request, active, after); if (request.typingTimer) await new Promise(resolve => { request.drain = resolve }); if (!request.cancelled) message.status ||= '连接完成' }
  catch (reason) { if (!request.cancelled) { message.status = state.value = failureStatus(reason.code); error.value = reason.message }; if (reason.code === 'CYBER_DISABLED' && !leaving) loadCapability() }
  finally { clearTimeout(request.typingTimer); clearTimeout(request.thinkingTimer); message.pending = false; if (current === request) { current = null; busy.value = false } }
}
async function consume(request, active, after = 0) {
  request.message.serverQuestion ||= request.id
  request.message.process ||= createProcessState(request.id)
  await receiveResponse(request.id, event => {
    if (leaving || request.cancelled || current !== request) return
    remember(active, request, event.seq)
    request.message.process=reduceProcess(request.message.process,event)
    if (event.type === 'process') {
      request.message.progress = stages[event.data.stage] || request.message.progress
      scrollBottom()
    }
    if (event.type === 'progress') step(request.message, stages[event.data.stage] || '主脑正在寻找线索')
    if (event.type === 'thinking') {
      if (!request.message.thinkingStartedAt) request.message.thinkingStartedAt = Date.now()
      const expert = event.data.expert || 'public'
      if (!request.thinkingBlocks[expert]) {
        request.thinkingBlocks[expert] = { expert, text: '' }
        request.message.thinkingBlocks.push(request.thinkingBlocks[expert])
      }
      ;(request.thinkingChars[expert] ||= []).push(...Array.from(event.data.text || ''))
      request.thinkingShown[expert] ||= 0
      typeThinking(request)
    }
    if (event.type === 'draft') { finishThinking(request); request.message.drafting = true; request.characters.push(...Array.from(event.data.text || '')); typeText(request) }
    if (event.type === 'sources') {
      // 正式流独立累积；已有草稿直接衔接审核结果，避免整篇重新打字。
      finishThinking(request)
      clearTimeout(request.typingTimer); request.typingTimer = null
      request.hadDraft = request.message.drafting
      request.characters = []; request.shown = 0; request.message.drafting = false
      if (!request.hadDraft) request.message.text = ''
      request.message.sources = event.data.sources || []; step(request.message, '已取得参考资料')
    }
    if (event.type === 'delta') {
      finishThinking(request); request.characters.push(...Array.from(event.data.text || ''))
      if (request.hadDraft) { request.shown = request.characters.length; request.message.text = request.characters.join(''); scrollBottom() }
      else typeText(request)
    }
    if (event.type === 'revision') {
      // 隐私复核改写了已下发文本：整段覆盖，而不是继续追加。
      finishThinking(request); request.characters = Array.from(event.data.text || ''); request.shown = request.characters.length
      request.message.text = request.characters.join(''); request.message.drafting = false; scrollBottom()
    }
    if (event.type === 'error') { request.message.drafting = false; clearTimeout(request.typingTimer); request.typingTimer = null; clearTimeout(request.thinkingTimer); request.thinkingTimer = null; request.characters = []; request.shown = 0; request.thinkingChars = {}; request.thinkingShown = {}; request.message.text = ''; request.message.thinking = ''; request.message.thinkingBlocks = []; request.message.thinkingDone = false; request.message.thinkingSeconds = 0; request.message.sources = []; request.drain?.() }
    if (event.type === 'done') { finishThinking(request); request.message.status = outcomeLabels[event.data.outcome] || '连接完成'; request.id = null; remember(active, null, event.seq) }
  }, request.controller.signal, after)
}
function copyDiagnostic(id) { navigator.clipboard?.writeText(id) }
async function loadCapability() {
  loading.value = true; error.value = ''
  try { const result = await cyberApi.capabilities(); if (!leaving) await applyCapability(result) }
  catch (reason) { if (!leaving) error.value = reason.message }
  finally { if (!leaving) loading.value = false }
}
async function applyCapability(result) {
  capability.value = result
  if (result.enabled === false) {
    cancel()
    voiceGeneration++
    clearTimeout(timer)
    if (recorder?.state === 'recording') { recorder.onstop = null; recorder.stop() }
    media?.getTracks().forEach(track => track.stop())
    recording.value = transcribing.value = false
    sidebarOpen.value = false; topic.value = null; search.value = ''; question.value = ''
    sessions.value = [makeSession()]; sessionId.value = sessions.value[0].id
  } else if (result.eligible) await restoreSession()
}
async function checkFeature() {
  if (document.hidden || leaving || loading.value) return
  try {
    const result = await cyberApi.capabilities()
    if (!leaving && (result.enabled === false) !== disabledMode.value) await applyCapability(result)
  } catch { /* Retry when the page becomes visible again. */ }
}
onMounted(async () => {
  document.addEventListener('visibilitychange', checkFeature)
  await loadCapability()
  const title = window.history.state?.articleTitle
  if (!leaving && canCompose.value && typeof title === 'string') {
    question.value = '请总结《' + title.slice(0, 300) + '》的主要内容，并列出资料来源。'
    inputArea.value?.focus()
  }
})
async function newSession() {
  batch.value = 0
  search.value = ''
  const item = makeSession(); sessions.value.unshift(item); sessionId.value = item.id; question.value = ''; error.value = ''; sidebarOpen.value = false; followBottom.value = true; if (cacheKey()) { try { const response = await cyberApi.createMeditation(); item.serverId = response.id; remember(item, null) } catch (reason) { error.value = reason.message } } nextTick(() => inputArea.value?.focus()) }
function trackScroll() { const el = messageArea.value; if (el) followBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 90 }
async function scrollBottom() { await nextTick(); if (followBottom.value && messageArea.value) messageArea.value.scrollTop = messageArea.value.scrollHeight }
function step(message, text) { if (message.steps.at(-1) !== text) message.steps.push(text); scrollBottom() }
function finishThinking(request) {
  const message = request.message
  clearTimeout(request.thinkingTimer); request.thinkingTimer = null
  for (const [expert, chars] of Object.entries(request.thinkingChars)) {
    request.thinkingShown[expert] = chars.length
    if (request.thinkingBlocks[expert]) request.thinkingBlocks[expert].text = chars.join('')
  }
  if ((!Object.keys(request.thinkingChars).length && !message.thinking) || message.thinkingDone) return
  message.thinkingDone = true
  message.thinkingSeconds = Math.max(1, Math.round((Date.now() - (message.thinkingStartedAt || Date.now())) / 1000))
}
function onKeydown(event) { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) { event.preventDefault(); send() } }
async function copyAnswer(message) { try { await navigator.clipboard.writeText(message.text); message.copied = true } catch { error.value = '复制失败，请选择回答文字手动复制。' } }
// 思考过程按专家分块、按到达内容逐字吐出，避免整段突现。
function typeThinking(request) {
  if (request.thinkingTimer || request.cancelled || leaving) return
  const tick = () => {
    if (request.cancelled || leaving) return
    let pending = 0
    for (const [expert, chars] of Object.entries(request.thinkingChars)) {
      const shown = request.thinkingShown[expert] || 0
      const remaining = chars.length - shown
      if (remaining > 0) {
        const speed = Math.max(1, Math.ceil(remaining / 40))
        request.thinkingShown[expert] = shown + Math.min(remaining, speed)
        if (request.thinkingBlocks[expert]) request.thinkingBlocks[expert].text = chars.slice(0, request.thinkingShown[expert]).join('')
      }
      if (request.thinkingShown[expert] < chars.length) pending += 1
    }
    scrollBottom()
    request.thinkingTimer = pending ? setTimeout(tick, 20) : null
  }
  tick()
}
// Type only text already delivered by the protected answer stream, preserving Unicode characters.
function typeText(request) {
  if (request.typingTimer || request.cancelled || leaving) return
  const tick = () => {
    if (request.cancelled || leaving) return
    const remaining = request.characters.length - request.shown
    // 草稿流按到达速率快速追赶，正式答案保持温和的打字节奏。
    const speed = request.message.drafting ? Math.max(2, Math.ceil(remaining / 10)) : Math.max(1, Math.ceil(request.characters.length / 20))
    request.shown += Math.min(remaining, speed)
    request.message.text = request.characters.slice(0, request.shown).join(''); scrollBottom()
    if (request.shown < request.characters.length) request.typingTimer = setTimeout(tick, 20)
    else { request.typingTimer = null; request.drain?.(); request.drain = null }
  }
  tick()
}
async function send() {
  if (leaving || !canCompose.value || !question.value.trim()) return
  const prompt = question.value.trim(), active = session.value
  question.value = ''; error.value = ''; busy.value = true; followBottom.value = true; voiceGeneration++
  if (!active.messages.length) active.title = prompt.slice(0, 22)
  active.messages.push({ id: ++sequence, role: 'user', text: prompt })
  const message = reactive({ id: ++sequence, role: 'assistant', question: prompt, text: '', thinking: '', thinkingBlocks: [], thinkingStartedAt: 0, thinkingDone: false, thinkingSeconds: 0, drafting: false, sources: [], steps: ['正在连接主脑'], pending: true, status: '', copied: false })
  active.messages.push(message); scrollBottom()
  const request = { controller: new AbortController(), cancelled: false, id: null, message, characters: [], shown: 0, typingTimer: null, thinkingBlocks: {}, thinkingChars: {}, thinkingShown: {}, thinkingTimer: null, drain: null }
  current = request
  try {
    const response = await cyberApi.connect({ inquiry: prompt, meditation_id: active.serverId || undefined, notice_version: capability.value.notice_version, client_request_id: crypto.randomUUID() })
    request.id = response.id
    active.serverId = response.meditation_id || active.serverId; remember(active, request)
    if (leaving || request.cancelled || current !== request) { try { await cyberApi.disconnect(request.id) } catch {} return }
    await consume(request, active)
    if (request.typingTimer) await new Promise(resolve => { request.drain = resolve })
    if (!request.cancelled && !leaving) { message.status ||= '连接完成'; state.value = message.status; step(message, message.status) }
  } catch (reason) {
    if (!leaving && !request.cancelled && current === request) {
      message.status = state.value = failureStatus(reason.code)
      error.value = reason.message
      step(message, message.status)
    }
    if (reason.code === 'CYBER_DISABLED' && !leaving) loadCapability()
  } finally {
    clearTimeout(request.typingTimer); message.pending = false
    if (current === request) { busy.value = false; current = null; nextTick(() => inputArea.value?.focus()) }
  }
}
async function cancel() {
  const request = current
  if (!request) return
  request.cancelled = true; request.controller.abort(); clearTimeout(request.typingTimer); clearTimeout(request.thinkingTimer); request.drain?.(); current = null
  request.message.pending = false; request.message.status = '连接已断开，回应未接收完整'
  if(request.message.process)request.message.process={...request.message.process,terminal:true,events:request.message.process.events.map(row=>['RUNNING','WAITING','PENDING'].includes(row.status)?{...row,status:'CANCELLED',title:row.title.replace(/进行中|等待前序任务|待执行/g,'已停止')}:row)}
  if (!leaving) { busy.value = false; state.value = '连接已断开，回应未接收完整' }
  if (request.id) { try { await cyberApi.disconnect(request.id) } catch {} }
}
async function record() {
  if (leaving || busy.value || transcribing.value || !capability.value.eligible) return
  if (recording.value) { recorder?.stop(); return }
  const generation = ++voiceGeneration
  const valid = () => !leaving && generation === voiceGeneration
  let capturedMedia
  try {
    error.value = ''
    if (!navigator.mediaDevices || !window.MediaRecorder) throw new Error('此浏览器不支持录音')
    capturedMedia = await navigator.mediaDevices.getUserMedia({ audio: true })
    if (!valid()) { capturedMedia.getTracks().forEach(track => track.stop()); return }
    media = capturedMedia
    const mime = ['audio/webm', 'audio/mp4'].find(type => MediaRecorder.isTypeSupported(type))
    if (!mime) throw new Error('浏览器录音格式不可用')
    const activeRecorder = new MediaRecorder(capturedMedia, { mimeType: mime }); recorder = activeRecorder; const parts = []
    activeRecorder.ondataavailable = event => parts.push(event.data)
    activeRecorder.onstop = async () => {
      clearTimeout(timer); capturedMedia.getTracks().forEach(track => track.stop()); if (valid()) { recording.value = false; transcribing.value = true }
      if (!valid()) return
      try {
        const wav = await toWav(new Blob(parts, { type: mime }))
        if (!valid()) return
        const form = new FormData(); form.append('audio', wav, 'voice.wav'); form.append('notice_version', capability.value.notice_version)
        const result = await cyberApi.transcribe(form)
        if (!valid()) return
        transcribing.value = false; question.value = result.text; await send()
      } catch (reason) { if (valid()) { if (reason.code === 'CYBER_DISABLED') loadCapability(); else error.value = `语音失败：${reason.message}` } }
      finally { if (valid()) transcribing.value = false }
    }
    activeRecorder.start(); recording.value = true; timer = setTimeout(() => { if (activeRecorder.state === 'recording') activeRecorder.stop() }, 59000)
  } catch (reason) { capturedMedia?.getTracks().forEach(track => track.stop()); if (valid()) error.value = `录音失败：${reason.message}` }
}
onBeforeUnmount(() => { leaving = true; document.removeEventListener('visibilitychange', checkFeature); voiceGeneration++; cancel(); clearTimeout(timer); if (recorder?.state === 'recording') { recorder.onstop = null; recorder.stop() } media?.getTracks().forEach(track => track.stop()) })
</script>
<style scoped>
.cyber-workspace { --chat-width: 860px; display: grid; grid-template-columns: 226px minmax(0, 1fr); flex: 1; min-height: 0; grid-template-rows: minmax(0, 1fr); box-sizing: border-box; overflow: hidden; color: var(--text); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-lg); box-shadow: var(--shadow); }
.charging-mode { grid-column:1 / -1; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; }
.charging-orb { width:min(94%,640px); border:0; background:transparent; color:inherit; }
.charging-orb :deep(.cyber-orb) { width:100%; }
.charging-mode h1 { font-size:clamp(22px,3vw,32px); }
button, textarea { font: inherit; } button { cursor: pointer; } button:disabled { cursor: not-allowed; opacity: .45; } button:focus-visible, textarea:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.chat-sidebar { display: flex; flex-direction: column; gap: 14px; min-width: 0; min-height: 0; padding: 24px 16px; border-right: 1px solid var(--line); background: color-mix(in srgb, var(--accent) 3%, var(--bg)); }
.sidebar-heading { display: flex; align-items: center; justify-content: space-between; font-size: 14px; font-weight: 650; padding: 0 8px; }.new-chat { padding: 12px; border: 1px solid color-mix(in srgb, var(--accent) 30%, var(--line)); border-radius: var(--radius-btn); background: color-mix(in srgb, var(--accent) 7%, var(--surface)); color: var(--accent-text); text-align: left; font-size: 14px; font-weight: 600; }.sidebar-caption { margin: 10px 8px 0; font-size: 12px; color: var(--muted); }.session-list { flex: 1; min-height: 0; overflow-y: auto; }.session-item { display: flex; align-items: center; width: 100%; gap: 9px; padding: 12px 10px; margin-bottom: 5px; text-align: left; color: var(--muted); border: 1px solid transparent; border-radius: var(--radius-sm); background: transparent; font-size: 13px; }.session-item.selected { background: var(--surface); border-color: var(--line); color: var(--text); }.session-item span { flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }.session-item small { font-size: 11px; white-space: nowrap; }.ui-icon { width: 18px; height: 18px; flex-shrink: 0; }.sidebar-about { display: flex; align-items: center; gap: 10px; border-top: 1px solid var(--line); padding-top: 20px; }.sidebar-about strong { font-size: 12px; }.sidebar-about p { font-size: 10px; color: var(--muted); margin: 5px 0 0; }
.chat-main { display: flex; flex-direction: column; min-width: 0; min-height: 0; position: relative; }.chat-header { display: flex; justify-content: space-between; align-items: center; flex-shrink: 0; gap: 12px; padding: 20px 28px; border-bottom: 1px solid var(--line); }.header-identity { display: flex; align-items: center; gap: 12px; }.chat-header h1 { font-size: 17px; line-height: 1.5; margin: 0; }.chat-header p { font-size: 12px; color: var(--muted); margin: 3px 0 0; }.connection-status { display: flex; align-items: center; gap: 6px; color: var(--muted); font-size: 11px; white-space: nowrap; }.connection-status i { width: 6px; height: 6px; border-radius: 50%; background: var(--muted); }.connection-status i.ready { background: var(--success); }
.chat-messages { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 30px clamp(20px, 5%, 64px); scrollbar-width: thin; }.chat-welcome { max-width: 680px; margin: 0 auto 12px; text-align: center; }.chat-welcome h2 { margin: 8px 0; font-size: clamp(24px, 2.4vw, 30px); font-weight: 650; letter-spacing: -.6px; }.chat-welcome p { font-size: 13px; line-height: 1.9; color: var(--muted); }

.chat-message { display: flex; align-items: flex-start; gap: 12px; max-width: var(--chat-width); margin: 0 auto 30px; }.message-body { min-width: 0; flex: 1; }.message-user { flex-direction: row-reverse; }.message-user .message-body { flex: 0 1 auto; max-width: 85%; }.user-bubble { background: color-mix(in srgb, var(--accent) 9%, var(--surface)); border: 1px solid color-mix(in srgb, var(--accent) 15%, var(--line)); border-radius: var(--radius-md); padding: 15px 21px; white-space: pre-wrap; overflow-wrap: anywhere; font-size: 16px; line-height: 1.8; }
.processing-status { color: var(--muted); font-size: 12px; line-height: 1.8; }
.draft-note { color: var(--muted); font-size: 12px; line-height: 1.8; margin: 0 0 2px; }
.process-dot { display: inline-block; flex: none; width: 6px; height: 6px; border-radius: 50%; background: var(--accent); }.process-dot.working { animation: pulse 1s ease-in-out infinite; }.thinking-stack { display: grid; gap: 8px; margin: 0 0 14px; }.thinking-stack .thinking-details { margin: 0; }.thinking-details { margin: 0 0 14px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: color-mix(in srgb, var(--bg) 55%, var(--surface)); font-size: 12px; }.thinking-details summary { display: flex; align-items: center; gap: 8px; padding: 10px 14px; cursor: pointer; color: var(--muted); }.thinking-details p { margin: 0; padding: 0 14px 12px; color: var(--muted); white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.8; }.answer-text { font-size: 16px; line-height: 1.95; white-space: pre-wrap; overflow-wrap: anywhere; }.source-details { margin-top: 18px; }.source-details summary { cursor: pointer; font-size: 11px; color: var(--muted); }.source-hint { margin-left: 8px; opacity: .7; font-size: 10px; }.source-details .source-list { margin-top: 10px; }.source-link { color: inherit; text-decoration: none; }.source-link:hover { border-color: var(--accent-border); }.typing-cursor { color: var(--accent-text); animation: pulse 1s steps(2) infinite; }.waiting-copy { color: var(--muted); font-size: 13px; }.source-list { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 20px; }.source-heading { width: 100%; font-size: 11px; color: var(--muted); }.source-chip { display: flex; align-items: center; gap: 7px; max-width: 100%; border: 1px solid var(--line); border-radius: var(--radius-sm); padding: 9px 12px; font-size: 11px; overflow-wrap: anywhere; }.source-chip .ui-icon { color: var(--accent-text); }.source-chip small { display: block; font-size: 10px; color: var(--muted); margin-top: 4px; }.message-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 14px; margin-top: 14px; color: var(--muted); font-size: 11px; }.message-actions button { display: inline-flex; align-items: center; gap: 5px; padding: 4px 0; border: 0; color: var(--muted); background: transparent; font-size: 11px; }.message-actions .ui-icon { width: 13px; height: 13px; }.incomplete { color: var(--warning); }
.composer-area { position: relative; flex-shrink: 0; padding: 12px clamp(20px, 5%, 64px) 18px; background: var(--surface); }.composer { max-width: var(--chat-width); margin: auto; padding: 14px 16px 12px; border: 1px solid color-mix(in srgb, var(--accent) 20%, var(--line)); border-radius: var(--radius-md); background: color-mix(in srgb, var(--bg) 35%, var(--surface)); box-shadow: var(--shadow); }.composer:focus-within { border-color: var(--accent); }.composer textarea { display: block; box-sizing: border-box; resize: none; width: 100%; padding: 0; min-height: 52px; max-height: 180px; background: transparent; border: 0; outline: none; color: var(--text); font-size: 14px; line-height: 1.7; }.composer textarea::placeholder { color: var(--muted); }.composer-toolbar, .composer-tools { display: flex; align-items: center; justify-content: space-between; gap: 14px; }.composer-tools { justify-content: flex-start; min-width: 0; }.voice-button { display: inline-flex; align-items: center; gap: 6px; border: 0; background: transparent; color: var(--muted); font-size: 12px; padding: 5px 0; }.voice-button svg { width: 17px; height: 17px; }.voice-button.recording { color: var(--danger); }.input-count { font-size: 10px; color: var(--muted); }.send-button { display: inline-flex; align-items: center; justify-content: center; gap: 12px; padding: 9px 17px; border: 0; border-radius: var(--radius-btn); background: var(--accent); color: var(--on-accent); font-size: 12px; white-space: nowrap; }.send-button span { font-size: 17px; }.stop-button span { font-size: 10px; }.composer-note { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 5px; max-width: var(--chat-width); margin: 10px auto 0; font-size: 10px; color: var(--muted); }.access-hint, .chat-error { max-width: var(--chat-width); margin: 0 auto 10px; color: var(--warning); font-size: 12px; line-height: 1.8; }.chat-error { color: var(--danger); }.chat-error button { border: 0; background: transparent; color: inherit; margin-left: 10px; text-decoration: underline; }.jump-bottom { position: absolute; left: 50%; top: -32px; transform: translateX(-50%); padding: 6px 14px; background: var(--surface); color: var(--accent-text); border: 1px solid var(--line); border-radius: var(--radius-btn); box-shadow: var(--shadow); font-size: 11px; }.icon-button { display: grid; place-items: center; width: 30px; height: 30px; padding: 0; color: var(--text); border: 1px solid var(--line); border-radius: 8px; background: transparent; }.sidebar-toggle, .mobile-close { display: none; }.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
/* A shared reading lane and theme tokens keep all three appearances coherent. */
/* Keep the avatar inside its own reply as the transcript follows the last line. */
.assistant-avatar {
  position: sticky;
  top: 8px;
  flex: none;
}
@container cyber-panel (max-width: 700px) {
  .assistant-avatar {
    top: 0;
    z-index: 1;
    background: var(--surface);
  }
  .chat-messages:not(.is-empty) {
    padding-top: 0;
    scroll-padding-top: 64px;
  }
  .chat-message:first-child { margin-top: 12px; }
}
.assistant-content {
  border: 1px solid var(--line);
  background: color-mix(in srgb, var(--bg) 55%, var(--surface));
  border-radius: var(--radius-md);
  padding: clamp(12px, 2vw, 22px);
  overflow-wrap: anywhere;
}
.chat-messages.is-empty { display: flex; flex-direction: column; }
.chat-messages.is-empty .chat-welcome { width: 100%; margin-block: auto; padding-block: 16px; }
.composer-area { border-top: 1px solid color-mix(in srgb, var(--line) 55%, transparent); }
.composer { box-sizing: border-box; }
.chat-sidebar { flex-shrink: 0; }
@keyframes pulse { 50% { opacity: .25; } }
@container cyber-panel (max-width: 1100px) { .cyber-workspace { grid-template-columns: 190px minmax(0, 1fr); }.chat-sidebar { padding-inline: 12px; }.chat-header { padding-inline: 20px; }.chat-messages { padding-inline: 22px; }.composer-area { padding-inline: 22px; } }
@container cyber-panel (max-width: 700px) { .cyber-workspace { position: relative; display: block; min-height: 0; border-radius: var(--radius-md); }.chat-main { height: 100%; }.chat-sidebar { display: none; }.chat-sidebar.is-open { box-sizing: border-box; display: flex; position: absolute; inset: 0 auto 0 0; width: min(260px, 85%); z-index: 3; box-shadow: var(--shadow); }.sidebar-toggle, .mobile-close { display: grid; }.chat-header { padding: 14px; }.header-identity { gap: 8px; }.chat-header h1 { font-size: 15px; }.connection-status { font-size: 10px; }.chat-messages { padding: 24px 14px; }.chat-welcome { margin-top: 8px; }.chat-welcome h2 { font-size: 24px; }.chat-welcome p { font-size: 12px; }.chat-message { gap: 8px; }.composer-area { padding: 10px 12px 12px; }.composer { padding: 12px; }.input-count { display: none; }.composer-note { font-size: 9px; }.message-assistant { flex-direction:column; align-items:stretch; gap:4px; }.user-bubble { padding:12px 16px; } }
@media (max-height: 600px) {
  .chat-header { padding: 8px 14px; }
  .chat-header p { display: none; }
  .chat-messages { padding-block: 12px; }
  .composer-area { padding-block: 8px; }
  .composer { padding: 8px; }
  .composer textarea { height: 36px; min-height: 36px; }
  .composer-note { display: none; }
}
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
.older-turns { display: block; margin: 0 auto 16px; padding: 7px 12px; color: var(--accent-text); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-btn); }
.cyber-workspace .new-chat { background:var(--portal-action); color:var(--portal-action-text); border:none }
.session-search { min-width:0; width:100%; box-sizing:border-box; padding:10px; background:var(--surface); color:var(--text); border:1px solid var(--line); border-radius:var(--radius-sm); font:inherit }
.chat-messages.is-empty { padding-block:8px }
.chat-messages.is-empty .chat-welcome { max-width:760px; padding-block:6px; container-type:inline-size }
.chat-welcome .cyber-greeting { font-size:clamp(18px,8cqw,30px); letter-spacing:.02em }
.cyber-greeting + p span { display:inline-block }
.welcome-core { width:min(100%,clamp(280px,calc(100vh - 464px),640px)); margin:auto; transition:transform .35s }
.welcome-core:hover { transform:scale(1.05) }
.chat-welcome h2 span,.query-head span,.query-head button,.topic-bar .ui-icon,.query-grid .ui-icon { color:var(--accent-text) }
.query-head,.topic-bar,.topic-bar button { display:flex; align-items:center; gap:8px }
.query-head { justify-content:space-between; margin:18px 0 8px; font-size:16px }
.query-head button { border:0; background:none; padding:8px; font-size:14px }
.query-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px }
.query-grid button,.topic-bar button,.topic-question { color:var(--text); background:color-mix(in srgb,var(--accent) 4%,var(--surface)); border:1px solid var(--line); border-radius:var(--radius-md); cursor:pointer }
.query-grid button { display:grid; grid-template-columns:1fr auto; text-align:left; row-gap:8px; padding:14px; font-size:14px }
.query-grid span { grid-column:2; color:var(--muted) }
.query-grid .ui-icon { grid-column:1 }
.query-grid button:nth-child(2) .ui-icon { color:var(--success) }
.query-grid button:nth-child(3) .ui-icon { color:var(--info) }
.topic-bar { max-width:var(--chat-width); margin:0 auto 10px; flex-wrap:wrap }
.topic-bar button { padding:6px 12px; font-size:13px; border-radius:var(--radius-btn) }
.topic-question { display:block; font-size:15px; text-align:left; padding:16px; width:100%; margin-bottom:12px }
.query-grid button:hover,.topic-bar button:hover,.topic-question:hover { border-color:var(--accent) }
@container (max-width:640px) {
  .query-grid { grid-template-columns:1fr; gap:6px }
  .query-grid button { display:flex; align-items:center; gap:10px; padding:10px }
  .query-grid span { order:1; margin-left:auto }
  .welcome-core { width:min(100%,48vh) }
}
@media(max-height:840px) { .query-head { margin-top:4px } }
@media(max-width:500px) { .topic-bar { gap:4px } .topic-bar button { padding:6px; gap:3px; font-size:12px } }
@media(prefers-reduced-motion:no-preference) {
  .query-grid button { animation:query-in .22s ease-out }
  @keyframes query-in { from { opacity:0; transform:translateY(6px) } }
}
</style>

<style src="./cyberTheme.css"></style>
