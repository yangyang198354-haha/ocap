<template>
  <section class="cyber-workspace" :style="keyboardStyle" :data-theme="theme.current" aria-label="赛博宇宙冥想" @keydown.esc="closePanels">
    <div v-if="disabledMode" class="charging-mode">
      <button class="tool exit" aria-label="返回首页" @click="$router.push('/')"><Icon name="home" /></button>
      <button class="charging-orb" aria-label="为赛博宇宙充能" @click="chargingOrb?.charge()"><CyberOrb ref="chargingOrb" /></button>
      <h1>赛博宇宙充能中</h1>
    </div>
    <div v-else id="frame" :class="{ open: sidebarOpen, fold: folded }">
      <button v-if="sidebarOpen || (reading && width <= 1180)" id="veil" aria-label="关闭面板" @click="closePanels" />
      <aside class="chat-sidebar" aria-label="历史冥想">
        <div class="brand">
          <img :src="logo" alt=""><div>赛博红枫<small>CYBER MAPLE</small></div>
          <button class="tool compact push" aria-label="关闭历史冥想" @click="closePanels"><Icon name="x" /></button>
        </div>
        <button class="primary new new-chat" :disabled="locked || !capability.eligible" @click="newSession">＋ 新的冥想</button>
        <label class="search"><Icon name="search" />
          <input v-model="search" type="search" maxlength="50" placeholder="搜索历史冥想" aria-label="搜索历史冥想">
        </label>
        <nav id="history" aria-label="冥想记录">
          <h2 class="sr-only sidebar-heading">历史冥想</h2>
          <template v-for="group in groups" :key="group.name">
            <h3>{{ group.name }}</h3>
            <button v-for="item in group.items" :key="item.id" class="session-item" :class="{chosen:item.id === sessionId}"
              :disabled="locked" :aria-current="item.id === sessionId ? 'true' : undefined" @click="selectSession(item)">
              <Icon name="chat" /><span>{{ item.title }}</span>
            </button>
          </template>
          <h3 v-if="historyLoading">正在加载…</h3>
          <button v-else-if="historyFailed" @click="listHistory(historyPage + 1)">加载失败，点击重试</button>
          <button v-else-if="hasMore" @click="listHistory(historyPage + 1)">加载更多</button>
          <h3 v-else-if="!groups.length">{{ search ? '未找到冥想记录' : '暂无冥想记录' }}</h3>
        </nav>
        <footer class="sidefoot">
          <button class="sideLink" @click="$router.push('/')"><Icon name="home" />返回首页</button>
          <button class="sideLink" @click="$router.push('/me')"><span class="avatar">{{ nickname.slice(0,1) }}</span>{{ nickname }}<Icon class="push" name="more" /></button>
        </footer>
      </aside>
      <div class="chat-main">
        <header id="bar" class="chat-header">
          <button class="tool" aria-label="历史冥想" title="历史冥想" @click="toggleHistory"><Icon name="panel" /></button>
          <button class="tool mobile" aria-label="新的冥想" :disabled="locked || !capability.eligible" @click="newSession"><Icon name="edit" /></button>
          <h1>{{ PORTAL_TITLES.cyber }}</h1>
          <span class="status">{{ loading ? '正在连接' : capability.eligible ? '主脑在线' : '暂不可开始冥想' }}</span>
          <div class="push"></div>
          <div id="themes">
            <button v-for="t in theme.list" :key="t.key" :class="{on:t.key === theme.current}" :disabled="saving" @click="choose(t.key)">
              <i class="dot" :class="t.key" />{{ t.name }}
            </button>
          </div>
          <button class="tool mobile" aria-label="切换主题" @click="openDialog('主题外观')"><i class="dot themeDot" :class="theme.current" /></button>
          <button class="tool" aria-label="更多" @click="openDialog('赛博宇宙')"><Icon name="more" /></button>
        </header>
        <div id="work">
          <div class="lane">
            <div id="mainScroll" ref="messageArea" class="chat-messages" tabindex="0" aria-label="冥想内容" @scroll="trackScroll">
              <div v-if="empty" id="start" class="chat-welcome">
                <div id="land"><div id="stars"></div></div>
                <button id="orb" aria-label="给赛博宇宙充能" @click="welcomeOrb?.charge()"><CyberOrb ref="welcomeOrb" class="welcome-core" /></button>
                <h2 class="cyber-greeting">在<em>赛博宇宙</em>，洞悉身边事</h2>
                <p id="intro">一笔支出，流向何处？一项决议，因何而起？<span>线索就藏在小区档案里。</span></p>
                <div id="homeInput" ref="homeInput" class="center"></div>
                <section v-if="capability.eligible" id="suggestions" class="center">
                  <div class="between query-head">
                    <h2><Icon name="spark" />冥想灵感</h2>
                    <button class="ghost" :disabled="!canCompose" @click="batch = (batch+1)%inspirations.length"><Icon name="refresh" />换一批</button>
                  </div>
                  <div id="cards" class="query-grid" aria-live="polite">
                    <button v-for="(item,i) in inspirations[batch]" :key="item" class="question" :disabled="!canCompose" @click="ask(item)">
                      <span class="tile"><Icon :name="marks[batch][i]" /></span><span>{{ item }}</span><Icon :name="phone ? 'next' : 'diag'" />
                    </button>
                  </div>
                </section>
                <div v-else-if="!loading && !error" id="gate">
                  <p class="access-hint">绑定手机号并完成有效业主或同住人认证后，即可在赛博宇宙冥想。</p>
                  <button class="primary" @click="$router.push(gate.path)">{{ gate.label }}</button>
                </div>
              </div>
              <div v-else id="thread">
                <button v-if="session.before" class="older-turns" type="button" :disabled="session.loadingOlder" @click="loadOlder">{{ session.loadingOlder ? '正在加载…' : '加载更早消息' }}</button>
                <p v-if="session.historyError" class="chat-error" role="alert">{{ session.historyError }}</p>
                <article v-for="(message, index) in session.messages" :key="message.id" class="chat-message" :class="`message-${message.role}`">
                  <div v-if="message.role === 'assistant'" class="mind assistant-avatar">
                    <CyberOrb small :still="index !== session.messages.length - 1" :state="message.pending ? (message.text ? 'speaking' : 'thinking') : 'idle'" />赛博主脑
                  </div>
                  <div class="message-body">
                    <div v-if="message.role === 'assistant'" class="assistant-content">
                      <p v-if="(message.pending && !message.text) || ((message.status === interrupted || message.status.startsWith(incomplete)) && message.progress)" class="processing-status" role="status"><span v-if="message.pending" class="process-dot working" />{{ message.pending ? pendingStatus(message) : message.progress }}</p>
                      <div v-if="message.thinkingBlocks?.length" class="thinking-stack">
                        <details v-for="(block, index) in message.thinkingBlocks" :key="block.expert" class="process thinking-details" :open="message.pending && !message.text">
                          <summary><span class="process-dot" :class="{ working: message.pending && !message.text }" />{{ thinkingLabels[block.expert] || '专家' }} · {{ message.thinkingDone ? (index === 0 ? `已深度思考（用时 ${message.thinkingSeconds || 1} 秒）` : '已深度思考') : '思考中…' }}</summary>
                          <p>{{ block.text }}</p>
                        </details>
                      </div>
                      <details v-else-if="message.thinking" class="process thinking-details" :open="message.pending && !message.text"><summary><span class="process-dot" :class="{ working: message.pending && !message.text }" />{{ message.thinkingDone ? `已深度思考（用时 ${message.thinkingSeconds || 1} 秒）` : '思考中…' }}</summary><p>{{ message.thinking }}</p></details>
                      <p v-if="message.drafting" class="draft-note" role="status">主脑正在整理回应，内容可能调整</p>
                      <div v-if="message.text || message.pending" class="answer answer-text">
                        <template v-if="message.pending">
                          <span>{{ message.text }}</span><span v-if="message.text" class="typing-cursor" aria-label="正在接收回应">▍</span>
                        </template>
                        <CyberAnswer v-else :text="message.text" :sources="message.sources" @cite="showSources(message,$event)" />
                      </div>
                      <div v-if="message.sources.length" class="refs">
                        <button class="ghost refBtn" @click="showSources(message)"><Icon name="book" />参考资料 · {{ message.sources.length }}</button>
                        <button v-for="(row,i) in message.sources" :key="i" class="cite" :title="sourceTitle(row)" @click="showSources(message,i)">
                          {{ i+1 }}<span class="sr-only">{{ sourceTitle(row) }}</span>
                        </button>
                      </div>
                      <div v-if="!message.pending" class="acts message-actions">
                        <small>{{ message.status }}</small>
                        <button v-if="message.text" class="ghost" @click="copyAnswer(message)"><Icon name="copy" />{{ message.copied ? '已复制' : '复制回应' }}</button>
                        <button v-if="message.serverQuestion && message.status !== '连接完成'" class="ghost" @click="copyDiagnostic(message.serverQuestion)">复制诊断编号</button>
                        <button class="ghost" :disabled="!canCompose" @click="edit(message.question)"><Icon name="edit" />重新编辑</button>
                      </div>
                    </div>
                    <div v-else class="user">{{ message.text }}</div>
                  </div>
                </article>
              </div>
            </div>
            <div id="dock" :class="{ 'has-topics':empty && capability.eligible }">
              <button v-if="!followBottom && !empty" id="jump" @click="followBottom = true; scrollBottom()">↓ 回到最新回复</button>
              <Teleport :to="homeInput || 'body'" :disabled="!homeInput || !empty || phone">
                <p v-if="error" class="chat-error" role="alert">{{ error }} <button v-if="!capability.eligible" @click="loadCapability">重试连接</button></p>
                <p v-if="recording || transcribing" class="voice-state" role="status">{{ recording ? '正在录音，最长 60 秒，点击麦克风结束' : '正在识别…' }}</p>
                <form v-show="capability.eligible" id="composer" class="center composer" @submit.prevent="send">
                  <textarea ref="inputArea" v-model="question" aria-label="问题" placeholder="此刻，你想探寻什么？" maxlength="2000" rows="1" :disabled="!canCompose" @keydown="onKeydown" />
                  <div class="tools">
                    <div v-if="empty && capability.eligible" id="topics" class="topic-bar">
                      <button v-for="(item,i) in topics" :key="item.name" type="button" :disabled="!canCompose" @click="openDialog(item.name,item)">
                        <Icon :name="['time','wallet','scale'][i]" />{{ item.name }}
                      </button>
                    </div>
                    <div class="toolsEnd">
                      <small v-if="question.length" class="desktop">{{ question.length }} / 2000</small>
                      <button id="voice" type="button" class="tool" :class="{active:recording}" :disabled="busy || transcribing || loading"
                        :aria-label="recording ? '结束录音' : '语音输入'" @click="record"><Icon :name="recording ? 'stop' : 'mic'" /></button>
                      <button v-if="busy" id="send" type="button" class="primary stop-button" aria-label="停止" @click="cancel"><Icon name="stop" /><span>停止</span></button>
                      <button v-else id="send" type="submit" class="primary" data-testid="send" aria-label="发送" :disabled="!canCompose || !question.trim()"><Icon name="send" /><span>发送</span></button>
                    </div>
                  </div>
                </form>
              </Teleport>
              <div v-if="capability.eligible" id="note" class="composer-note"><span>请结合原始资料核实主脑回应</span><span>Enter 发送　Shift + Enter 换行</span></div>
              <span class="sr-only" role="status">{{ busy ? pendingStatus(session.messages.at(-1)) : state }}</span>
            </div>
          </div>
          <section v-if="reading" id="reader" aria-label="参考资料">
            <header><h2><Icon name="book" />参考资料</h2><button class="tool" aria-label="关闭参考资料" @click="closePanels"><Icon name="x" /></button></header>
            <div id="papers">
              <button v-for="(row,i) in reading.sources" :key="i" class="source" :class="{selected:i===selected}" @click="selected=i">
                <b>{{ i+1 }}</b><span>{{ sourceTitle(row) }}<small>{{ row.source_date || '日期未标注' }} {{ row.images?.length ? 'OCR' : '' }}</small></span>
              </button>
              <div v-if="source" class="paper">
                <h3>{{ sourceTitle(source) }}</h3>
                <p v-if="source.locator && source.title">{{ source.locator }}</p>
                <p v-if="source.article">{{ source.article }}</p>
                <button v-if="source.url" class="ghost" @click="$router.push(source.url)">查看原文 ↗</button>
                <button v-else-if="source.kind === 'finance_summary'" class="ghost" @click="$router.push('/reports')">查看财务报表 ↗</button>
                <button class="pick" :disabled="!canCompose" @click="edit('根据《'+sourceTitle(source)+'》，')"><Icon name="chat" />引用追问</button>
              </div>
            </div>
          </section>
        </div>
      </div>
      <dialog ref="dialog" @close="topic=null" aria-labelledby="modal-title">
        <header><h2 id="modal-title">{{ modal }}</h2><button class="tool" aria-label="关闭" @click="dialog.close()"><Icon name="x" /></button></header>
        <template v-if="topic">
          <button v-for="item in topic.inquiries" :key="item" class="pick topic-question" :disabled="!canCompose" @click="ask(item)">{{ item }}<Icon name="next" /></button>
        </template>
        <template v-else-if="modal==='主题外观'">
          <button v-for="t in theme.list" :key="t.key" class="pick" :class="{selected:t.key===theme.current}" :disabled="saving" @click="choose(t.key)">
            <i class="dot" :class="t.key" />{{ t.name }}<Icon v-if="t.key===theme.current" name="ok" />
          </button>
        </template>
        <template v-else-if="modal">
          <p>{{ capability.notice }}</p>
          <button class="pick" @click="$router.push('/')"><Icon name="home" />返回首页</button>
          <button class="pick" @click="$router.push('/info')"><Icon name="doc" />信息公开</button>
          <button class="pick" @click="$router.push('/me')"><Icon name="user" />我的</button>
        </template>
      </dialog>
    </div>
  </section>
</template>
<script setup>
import { watch, ref, computed, reactive, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { cyberApi } from '@/shared/api'
import { PORTAL_TITLES } from '@/layout/menus'
import { receiveResponse } from '@/shared/cyberStream'
import {createProcessState,reduceProcess,restoreProcess} from '@/shared/cyberProcess'
import { toWav } from '@/shared/cyberAudio'
import CyberOrb from './CyberOrb.vue'
import { inspirations, topics } from '../../../shared/cyberInspirations.mjs'
import CyberAnswer from './parts/CyberAnswer.vue'
import Icon from './parts/CyberIcon.vue'
import { useThemeStore } from '@/theme/store'
import { useAuthStore } from '@/stores/auth'
const capability = ref({}), loading = ref(true), question = ref(''), error = ref(''), state = ref('')
const chargingOrb = ref(null)
const disabledMode = computed(() => capability.value.enabled === false)
const busy = ref(false), recording = ref(false), transcribing = ref(false), sidebarOpen = ref(false)
const inputArea = ref(), messageArea = ref(), followBottom = ref(true)
let sequence = 0
const newSessionTitle = '新的冥想'
const makeSession = () => ({ id: ++sequence, time: Date.now(), serverId: null, title: newSessionTitle, messages: [], before: null, loadingOlder: false, historyError: '' })
const sessions = ref([makeSession()]), sessionId = ref(sessions.value[0].id)
const session = computed(() => sessions.value.find(item => item.id === sessionId.value))
const locked = computed(() => loading.value || busy.value || recording.value || transcribing.value)
const canCompose = computed(() => !disabledMode.value && capability.value.eligible && !loading.value && !locked.value)
const batch = ref(0)
const search = ref('')
const topic = ref(null)
const marks = [['doc','wallet','time'],['bell','chart','book'],['orbit','wallet','scale']]
function ask(text) {
  if (!canCompose.value) return
  dialog.value?.close?.()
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
const theme = useThemeStore()
const auth = useAuthStore()
const nickname = computed(() => auth.me?.profile?.nickname || '业主')
const logos = import.meta.glob('../../../miniprogram/static/login/*-maple.png', { eager:true, import:'default' })
const logo = computed(() => logos['../../../miniprogram/static/login/'+theme.current+'-maple.png'])
const gate = computed(() => ({
  PHONE: { label:'绑定手机号', path:'/me/phone' },
  OWNER_PENDING: { label:'查看认证申请', path:'/units/appeals' },
  RESIDENT_PENDING: { label:'查看同住申请', path:'/units/applications' }
}[capability.value.gate] || { label:'去认证', path:'/units/pick?guide=1' }))
const saving = ref(false)
const modal = ref(''), dialog = ref(), welcomeOrb = ref(), homeInput = ref()
const width = ref(window.innerWidth), phone = computed(() => width.value < 768)
const empty = computed(() => !session.value.messages.length)
const folded = ref(false), reading = ref(null), selected = ref(0)
const source = computed(() => reading.value?.sources[selected.value])
const sourceTitle = row => row.title || row.locator || '位置未标注'
function closePanels() {
  reading.value = null
  sidebarOpen.value = false
}
function toggleHistory() {
  if (width.value > 1040) folded.value = !folded.value
  else { reading.value = null; sidebarOpen.value = !sidebarOpen.value }
}
// iOS 和部分 Android 浏览器弹出键盘时只缩小可视视口。
const keyboardStyle = ref(null)
const viewport = window.visualViewport
function syncViewport() {
  const lifted = phone.value && viewport?.scale === 1 && window.innerHeight - viewport.height > 100
  keyboardStyle.value = lifted ? {
    position:'fixed', top:viewport.offsetTop+'px', left:0, height:viewport.height+'px', zIndex:1000
  } : null
  if (!empty.value && followBottom.value) scrollBottom()
}
onMounted(() => {
  viewport?.addEventListener('resize',syncViewport)
  viewport?.addEventListener('scroll',syncViewport)
})
onBeforeUnmount(() => {
  viewport?.removeEventListener('resize',syncViewport)
  viewport?.removeEventListener('scroll',syncViewport)
})
function resize() {
  const changed = width.value !== window.innerWidth
  width.value = window.innerWidth
  syncViewport()
  if (width.value > 1040) sidebarOpen.value = false
  if (changed && width.value <= 1180) reading.value = null
}
function fitInput() {
  const el = inputArea.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = el.scrollHeight + 'px'
}
watch([question, width, homeInput], fitInput, {flush:'post'})
window.addEventListener('resize',resize)
onBeforeUnmount(() => window.removeEventListener('resize',resize))
function openDialog(title, item = null) {
  modal.value = title
  topic.value = item
  dialog.value.showModal?.()
}
async function choose(key) {
  dialog.value?.close?.()
  if (saving.value || theme.current === key) return
  saving.value = true
  try { await theme.select(key) }
  catch { error.value = '主题保存失败，请重试。' }
  finally { saving.value = false }
}
function edit(text) {
  if (width.value <= 1180) closePanels()
  question.value = text
  nextTick(() => inputArea.value?.focus())
}
function showSources(message, index = 0) {
  selected.value = index
  reading.value = message
}
function latestSources() {
  const last = session.value.messages.at(-1)
  if (!last) { nextTick(() => messageArea.value?.scrollTo?.(0,0)); return }
  if (width.value > 1180 && last.sources.length && !last.pending) showSources(last)
  scrollBottom()
}
const historyLoading = ref(false), historyFailed = ref(false), hasMore = ref(false), historyPage = ref(0)
const results = ref([])
let historyVersion = 0, searchTimer
const groups = computed(() => {
  const today = new Date().setHours(0,0,0,0)
  const byDay = { '今天':[], '昨天':[], '近 7 天':[], '更早':[] }
  const q = search.value.trim().toLowerCase()
  const items = sessions.value.filter(s => (s.messages.length || s.id === sessionId.value || s.draft) && s.title.toLowerCase().includes(q))
  for (const row of results.value) {
    if (!items.some(s => s.serverId === row.serverId)) items.push(row)
  }
  for (const row of items.sort((a,b) => b.time - a.time)) {
    const days = Math.round((today - new Date(row.time).setHours(0,0,0,0)) / 86400000)
    byDay[days <= 0 ? '今天' : days === 1 ? '昨天' : days < 7 ? '近 7 天' : '更早'].push(row)
  }
  return Object.entries(byDay).filter(([,items]) => items.length).map(([name,items]) => ({name,items}))
})
async function listHistory(page = 1) {
  if (!cacheKey() || !capability.value.eligible || !cyberApi.meditations) return
  const version = ++historyVersion
  historyLoading.value = true
  historyFailed.value = false
  try {
    const data = await cyberApi.meditations({q:search.value.trim(),page})
    if (version !== historyVersion || leaving) return
    const rows = data.items.map(row => {
      const known = sessions.value.find(s => s.serverId === row.id)
      if (known) {
        known.title = row.title || known.title
        known.time = Date.parse(row.updated_at)
        return known
      }
      return {id:row.id, serverId:row.id, title:row.title, time:Date.parse(row.updated_at)}
    })
    results.value = page === 1 ? rows : results.value.concat(rows)
    historyPage.value = page
    hasMore.value = data.has_more
  } catch { if (version === historyVersion) historyFailed.value = true }
  finally { if (version === historyVersion) historyLoading.value = false }
}
watch(search, () => {
  historyVersion++
  results.value = []
  historyPage.value = 0
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => listHistory(),250)
})
onBeforeUnmount(() => clearTimeout(searchTimer))
function activate(item) {
  session.value.draft = question.value
  sessionId.value = item.id
  question.value = item.draft || ''
  error.value = ''
  closePanels()
  followBottom.value = true
  remember(item,null)
  latestSources()
}
async function selectSession(row) {
  if (locked.value) return
  const known = sessions.value.find(item => item.id === row.id || (row.serverId && row.serverId === item.serverId))
  if (known) {
    if (!known.serverId && cacheKey()) localStorage.removeItem(cacheKey())
    activate(known)
    return
  }
  loading.value = true
  try {
    const data = await cyberApi.meditation(row.serverId)
    if (leaving || disabledMode.value) return
    sessions.value.push({...makeSession(),serverId:data.id,time:row.time,title:row.title})
    const item = sessions.value.at(-1)
    activate(item)
    await restoreTurns(item,data)
  } catch (reason) { closePanels(); error.value = reason.message || '无法加载冥想记录' }
  finally { loading.value = false }
}
async function restoreTurns(active,data) {
  active.messages = [...data.rounds].reverse().flatMap(toMessages)
  active.before = data.next_before || null
  const running = data.rounds.find(turn => ['QUEUED', 'RUNNING'].includes(turn.state))
  if (running && !running.unavailable) {
    const message = active.messages.find(item => item.serverQuestion === running.id)
    await receive(active, message, running.id, running.last_seq || 0)
  }
  if (!leaving && active === session.value) latestSources()
}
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
    active.title = data.rounds.at(-1)?.inquiry.slice(0, 40) || newSessionTitle
    await restoreTurns(active,data)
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
  const switched = result.user_id !== capability.value.user_id
  capability.value = result
  if (result.enabled === false || !result.eligible || switched) {
    historyVersion++
    results.value = []
    historyLoading.value = historyFailed.value = hasMore.value = false
    closePanels()
    cancel()
    voiceGeneration++
    clearTimeout(timer)
    if (recorder?.state === 'recording') { recorder.onstop = null; recorder.stop() }
    media?.getTracks().forEach(track => track.stop())
    recording.value = transcribing.value = false
    sidebarOpen.value = false; topic.value = null; search.value = ''; question.value = ''
    sessions.value = [makeSession()]; sessionId.value = sessions.value[0].id
  }
  if (result.enabled !== false && result.eligible) {
    await restoreSession()
    if (!leaving) listHistory()
  }
}
async function checkFeature() {
  if (document.hidden || leaving || loading.value) return
  try {
    const result = await cyberApi.capabilities()
    if (!leaving && ((result.enabled === false) !== disabledMode.value ||
      result.eligible !== capability.value.eligible || result.user_id !== capability.value.user_id)) {
      loading.value = true
      try { await applyCapability(result) } finally { loading.value = false }
    }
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
  if (locked.value) return
  batch.value = 0
  search.value = ''
  if (empty.value && !question.value && !error.value) {
    closePanels()
    inputArea.value?.focus()
    return
  }
  const item = makeSession()
  sessions.value.unshift(item)
  activate(sessions.value[0])
  if (cacheKey()) {
    localStorage.removeItem(cacheKey())
    loading.value = true
    try {
      const response = await cyberApi.createMeditation()
      item.serverId = response.id
      remember(item,null)
    } catch (reason) { error.value = reason.message }
    finally { loading.value = false }
  }
  nextTick(() => inputArea.value?.focus())
}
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
function onKeydown(event) { if (!phone.value && event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) { event.preventDefault(); send() } }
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
  reading.value = null
  active.time = Date.now()
  if (!active.messages.length) active.title = prompt.slice(0, 40)
  active.messages.push({ id: ++sequence, role: 'user', text: prompt })
  const message = reactive({ id: ++sequence, role: 'assistant', question: prompt, text: '', thinking: '', thinkingBlocks: [], thinkingStartedAt: 0, thinkingDone: false, thinkingSeconds: 0, drafting: false, sources: [], steps: ['正在连接主脑'], pending: true, status: '', copied: false })
  active.messages.push(message); scrollBottom()
  const request = { controller: new AbortController(), cancelled: false, id: null, message, characters: [], shown: 0, typingTimer: null, thinkingBlocks: {}, thinkingChars: {}, thinkingShown: {}, thinkingTimer: null, drain: null }
  current = request
  try {
    const response = await cyberApi.connect({ inquiry: prompt, meditation_id: active.serverId || undefined, notice_version: capability.value.notice_version, client_request_id: crypto.randomUUID() })
    request.id = response.id
    if (leaving || request.cancelled || current !== request) { try { await cyberApi.disconnect(request.id) } catch {} return }
    active.serverId = response.meditation_id || active.serverId
    remember(active, request)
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
    if (current === request) { busy.value = false; current = null; latestSources(); if (!phone.value) nextTick(() => inputArea.value?.focus()) }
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
        transcribing.value = false
        edit((question.value + result.text).slice(0,2000))
      } catch (reason) { if (valid()) { if (reason.code === 'CYBER_DISABLED') loadCapability(); else error.value = `语音失败：${reason.message}` } }
      finally { if (valid()) transcribing.value = false }
    }
    activeRecorder.start(); recording.value = true; timer = setTimeout(() => { if (activeRecorder.state === 'recording') activeRecorder.stop() }, 59000)
  } catch (reason) { capturedMedia?.getTracks().forEach(track => track.stop()); if (valid()) error.value = `录音失败：${reason.message}` }
}
onBeforeUnmount(() => { leaving = true; document.removeEventListener('visibilitychange', checkFeature); voiceGeneration++; cancel(); clearTimeout(timer); if (recorder?.state === 'recording') { recorder.onstop = null; recorder.stop() } media?.getTracks().forEach(track => track.stop()) })
</script>

<style scoped src="./cyberTheme.css"></style>
