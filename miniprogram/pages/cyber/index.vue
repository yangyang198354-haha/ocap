<template>
  <ThemeRoot :motion="motion" :hide-tabs="keyboard || !!sheet">
    <view class="cyber" :class="'skin-'+theme.current" :style="layout">
      <view v-if="disabledMode || (checking && !capability.user_id)" class="charging-mode">
        <button class="cy-btn charging-orb" aria-label="为赛博宇宙充能" :disabled="!disabledMode" @click="chargingOrb?.charge()">
          <CyberOrb ref="chargingOrb" :key="disabledMode ? 'charging' : 'checking'" :charging="disabledMode" :paused="!visible" />
        </button>
        <view v-if="disabledMode" class="headline charging-title">赛博宇宙充能中</view>
        <view v-else class="muted">正在确认使用权限…</view>
      </view>
      <template v-else>
      <view class="nav" :style="navStyle">
        <button class="cy-btn icon-button" aria-label="历史冥想" :disabled="locked || !allowed" @click="showHistory"><view class="menu-icon" /></button>
        <button class="cy-btn icon-button" aria-label="新的冥想" :disabled="locked || !allowed" @click="newMeditation"><view class="new-icon" /></button>
        <view class="nav-title">赛博宇宙</view>
      </view>
      <scroll-view id="meditation-scroll" class="meditation-feed" scroll-y :scroll-top="scrollTop" :scroll-into-view="target"
        @scroll="onScroll" @scrolltolower="following = true" :lower-threshold="55">
        <view v-if="!allowed || !rounds.length" class="welcome">
          <view class="intro">
            <CyberOrb :paused="!visible" />
            <view v-if="checking" class="muted">正在确认使用权限…</view>
            <view v-else-if="!allowed" class="gate box">
              <view class="headline">{{ gate[0] }}</view><view class="desc">{{ gate[1] }}</view>
              <button class="cy-btn primary" @click="authorize">{{ gate[2] }}</button>
              <button class="cy-btn link" @click="browse">浏览公开资料</button>
            </view>
            <template v-else>
              <view class="headline cyber-greeting">在<text class="accent">赛博宇宙</text>，洞悉身边事</view>
              <view class="desc">一笔支出，流向何处？一项决议，因何而起？<text class="welcome-clue">线索就藏在小区档案里。</text></view>
            </template>
          </view>
          <view v-if="allowed" class="box inspirations">
            <view class="between"><view class="heading"><text class="accent">✦　</text>冥想灵感</view>
              <button class="cy-btn link" @click="batch=(batch+1)%inspirations.length">↻ 换一批</button></view>
            <button v-for="(item,i) in inspirations[batch]" :key="item" class="cy-btn inspiration" :disabled="locked" @click="startInquiry(item)">
              <text class="tile" :class="'tile-'+i">{{ marks[i] }}</text><text class="grow">{{ item }}</text><text class="muted">›</text>
            </button>
          </view>
        </view>
        <view v-else class="meditation-thread">
          <button v-if="historyCursor" class="cy-btn link older" :disabled="loadingOlder" @click="loadOlder">{{ loadingOlder ? '正在加载…' : '加载更早消息' }}</button>
          <view v-for="(round,i) in rounds" :key="round.localKey || round.id" :id="'cyber-round-'+round.id">
            <CyberMeditation :round="round" :connecting="busy && i===rounds.length-1" :latest="i===rounds.length-1"
              :pending-response="i===rounds.length-1 ? pendingResponse : ''" :locked="locked" :paused="!visible"
              @source="viewSource" @connect="startInquiry" @edit-inquiry="editInquiry" />
          </view>
        </view>
        <view id="meditation-end" />
      </scroll-view>
      <view v-if="allowed" class="dock">
        <button v-if="!following && rounds.length" class="cy-btn latest" @click="jump">↓ 回到最新</button>
        <view v-if="error" class="error">{{ error }}</view>
        <view v-if="!rounds.length && !keyboard" class="topics">
          <button v-for="(item,i) in topics" :key="item.name" class="cy-btn pill" @click="showTopic(i)"><text class="accent">{{ topicIcons[i] }} </text>{{ item.name }}</button>
        </view>
        <view class="connector">
          <button class="cy-btn icon-button" aria-label="语音输入" :disabled="locked" @click="record"><view class="mic" /><text class="sr">语音输入</text></button>
          <textarea v-if="!sheet" id="inquiry" v-model="inquiry" class="input" auto-height :maxlength="2000"
            :focus="focused" :adjust-position="false" :show-confirm-bar="false" confirm-type="send"
            placeholder="此刻，你想探寻什么？" placeholder-class="muted" @confirm="connect" @focus="focusInput" @blur="blurInput" @keyboardheightchange="keyboardChanged" />
          <view v-else class="input muted">此刻，你想探寻什么？</view>
          <button v-if="busy" class="cy-btn icon-button connect" aria-label="断开连接" @click="disconnect">断开连接</button>
          <button v-else class="cy-btn icon-button connect" aria-label="连接" :disabled="locked || !inquiry.trim()" @click="connect">连接</button>
        </view>
        <view class="disclaimer">{{ transcribing ? '正在转写，完成后请确认' : '请结合原始资料核实主脑回应' }}</view>
      </view>
      <view v-if="sheet" class="mask" @click="closeSheet">
        <view class="sheet" :class="{drawer:sheet==='history'}" @click.stop>
          <view class="between"><view class="heading">{{ sheetTitle }}</view><button class="cy-btn icon-button" aria-label="关闭" @click="closeSheet">×</button></view>
          <template v-if="sheet==='history'">
            <button class="cy-btn primary" @click="newMeditation">＋ 新的冥想</button>
            <input v-model="search" class="field" type="text" placeholder="搜索历史冥想" :maxlength="50" />
            <scroll-view class="history-list" scroll-y @scrolltolower="loadMeditations">
              <view v-for="group in groups" :key="group.name">
                <view class="group-label">{{ group.name }}</view>
                <view v-for="row in group.rows" :key="row.id" class="between history-row" :class="{active:row.id===meditationId}">
                  <button class="cy-btn grow" @click="openMeditation(row.id)">{{ row.title || '新的冥想' }}</button>
                  <button class="cy-btn icon-button" aria-label="管理冥想" @click="manage(row)">•••</button>
                </view>
              </view>
              <view v-if="!groups.length && !listLoading" class="desc">{{ search ? '未找到匹配的冥想' : '还没有冥想记录' }}</view>
              <button v-if="hasMore" class="cy-btn link" :disabled="listLoading" @click="loadMeditations">{{ listLoading ? '正在加载…' : '加载更多冥想' }}</button>
            </scroll-view>
          </template>
          <template v-else-if="sheet==='options'">
            <view class="desc">{{ selected.title }}</view>
            <view class="actions"><button class="cy-btn" @click="sheet='remove'">删除冥想</button><button class="cy-btn primary" @click="sheet='rename'">重命名</button></view>
          </template>
          <template v-else-if="sheet==='rename' || sheet==='remove'">
            <input v-if="sheet==='rename'" v-model="name" class="field" :maxlength="50" placeholder="输入冥想名称" />
            <view v-else class="desc">将「{{ selected.title }}」从你的历史冥想中移除，移除后无法恢复。</view>
            <view class="actions"><button class="cy-btn" :disabled="saving" @click="sheet='history'">取消</button>
              <button class="cy-btn primary" :disabled="saving || (sheet==='rename' && !name.trim())" @click="saveMeditation">{{ sheet==='rename'?'保存':'确认删除' }}</button></view>
          </template>
          <template v-else-if="sheet==='topic'">
            <button v-for="q in topic.inquiries" :key="q" class="cy-btn inspiration between" @click="startInquiry(q)">{{ q }}<text>↗</text></button>
          </template>
          <template v-else-if="sheet==='voice'">
            <view class="clock">00:{{ seconds < 10 ? '0' : '' }}{{ seconds }}</view>
            <view class="wave"><view v-for="i in 31" :key="i" :style="{animationDelay: -(i * 37 % 145)/100 + 's'}" /></view>
            <view class="voice-desc">正在聆听，最长 60 秒<view class="desc">完成后可编辑转写内容，再点击连接</view></view>
            <view class="actions"><button class="cy-btn" @click="closeSheet">取消</button><button class="cy-btn primary" @click="finishVoice">完成</button></view>
          </template>
          <template v-else-if="sheet==='source'">
            <view class="heading">{{ sourceName(source) }}</view>
            <view class="desc">{{ source.source_date || '时间未知' }}　{{ source.article || '' }} {{ source.locator || '' }}</view>
            <view v-if="source.images?.length" class="error">扫描件文字由 OCR 识别，请对照原件核实。</view>
            <scroll-view v-if="reportId(source)" scroll-y class="report-detail">
              <ReportContent :report-id="reportId(source)" />
            </scroll-view>
            <button v-else-if="sourceUrl" class="cy-btn primary" @click="openSource">查看原文</button>
            <view v-else class="muted">此资料暂未提供可直接打开的原文。</view>
          </template>
          <view v-if="sheetError" class="error">{{ sheetError }}</view>
        </view>
      </view>
      </template>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { navigatePortal } from '@/utils/menu'
import { computed, ref, watch, nextTick, onBeforeUnmount } from 'vue'
import { onShow, onHide } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { usePortalMotion } from '@/utils/portalMotion'
import CyberOrb from './CyberOrb.vue'
import CyberMeditation from './CyberMeditation.vue'
import ReportContent from '../reports/ReportContent.vue'
import { useThemeStore } from '@/store/theme'
import { api, cyberTranscribe } from '@/utils/api'
import { receiveResponse } from '@/utils/cyberStream'
import { createProcessState, reduceProcess, restoreProcess } from '@/utils/cyberProcess'
import { topics, inspirations, gates, meditationGroups, sourcePath, reportId, sourceName } from '@/utils/cyberPresentation'

const theme = useThemeStore()
const visible = ref(true)
const marks = ['▤','¥','◷'], topicIcons = ['◷','¥','⚖']
const info = uni.getWindowInfo?.() || uni.getSystemInfoSync?.() || {}
const capsule = uni.getMenuButtonBoundingClientRect?.()
const top = capsule?.top || (info.statusBarHeight || 20) + 5
const navHeight = top + (capsule?.height || 32) + 6
const navStyle = { paddingTop: top + 'px', height: navHeight + 'px' }
const keyboard = ref(0), focused = ref(false)
const layout = computed(() => ({ bottom: keyboard.value ? keyboard.value+'px' : 'calc(64px + env(safe-area-inset-bottom))' }))
const batch = ref(0), topic = ref(topics[0]), source = ref({}), sheet = ref(''), sheetError = ref('')
const sourceUrl = computed(() => sourcePath(source.value))
const titles = { history:'历史冥想', options:'管理冥想', rename:'重命名冥想', remove:'删除这次冥想？', voice:'语音输入', source:'参考资料' }
const sheetTitle = computed(() => sheet.value==='topic' ? topic.value.name : titles[sheet.value])
const capability = ref({}), checking = ref(true), error = ref('')
const chargingOrb = ref(null)
const disabledMode = computed(() => capability.value.enabled === false)
const allowed = computed(() => !checking.value && !disabledMode.value && capability.value.eligible)
const gate = computed(() => gates[capability.value.gate] || gates.CERTIFY)
const busy = ref(false), restoring = ref(false), recording = ref(false), transcribing = ref(false)
const locked = computed(() => busy.value || restoring.value || recording.value || transcribing.value)
const inquiry = ref(''), pendingResponse = ref(''), rounds = ref([]), meditationId = ref(null)
const historyCursor = ref(null), loadingOlder = ref(false), following = ref(true), scrollTop = ref(0), target = ref('')
const meditations = ref([]), selected = ref({}), name = ref(''), search = ref('')
const listLoading = ref(false), hasMore = ref(false), saving = ref(false)
const groups = computed(() => meditationGroups(meditations.value, search.value))
let searchTimer
let featureTimer, checkingFeature = false
let activeRound, leaving = false, epoch = 0, page = 0, listVersion = 0, scrollHeight = 0, position = 0
let recorder, voiceGeneration = 0, voiceRun, clock, scrollTimer
const seconds = ref(0)
const cacheKey = () => capability.value.user_id ? 'ocap_cyber_meditation_current:' + capability.value.user_id : null

function focusInput(e) { keyboard.value = e.detail?.height || 0 }
function blurInput() { focused.value = false; keyboard.value = 0 }
function keyboardChanged(e) {
  keyboard.value = e.detail.height || 0
  if (following.value) jump()
}
function onScroll(e) {
  const detail = e.detail
  position = detail.scrollTop
  scrollHeight = detail.scrollHeight
  if (viewportHeight) following.value = scrollHeight - position - viewportHeight < 65
}
let viewportHeight = 0
watch(keyboard, () => measure())
async function measure() {
  await nextTick()
  if (!uni.createSelectorQuery) return
  const query = uni.createSelectorQuery()
  query.select('#meditation-scroll').boundingClientRect()
  query.exec(([rect]) => { viewportHeight = rect?.height || 0 })
}
async function jump() {
  following.value = true
  target.value = ''
  await nextTick()
  target.value = 'meditation-end'
}
function follow() {
  if (!following.value || scrollTimer) return
  scrollTimer = setTimeout(() => {
    scrollTimer = null
    if (!leaving && following.value) jump()
  }, 100)
}
function remember() {
  const key = cacheKey()
  if (!key) return
  if (meditationId.value) uni.setStorageSync(key, { meditation:meditationId.value })
  else uni.removeStorageSync(key)
}
function resetMeditation() {
  rounds.value = []
  historyCursor.value = meditationId.value = null
  inquiry.value = pendingResponse.value = error.value = ''
  following.value = true
  batch.value = 0
}
function newMeditation() {
  if (locked.value) return
  closeSheet()
  resetMeditation()
  remember()
  measure()
}
const restored = data => [...data.rounds].reverse().map(t => ({ ...t, process:restoreProcess(t.process,t.id) }))
async function anchor(id) {
  if (!id || !uni.createSelectorQuery) return null
  return new Promise(resolve => {
    const q = uni.createSelectorQuery()
    q.select('#cyber-round-'+id).boundingClientRect()
    q.select('#meditation-scroll').scrollOffset()
    q.exec(([rect,viewport]) => resolve(rect && viewport ? { top:rect.top, scrollTop:viewport.scrollTop } : null))
  })
}
async function loadOlder() {
  if (!historyCursor.value || loadingOlder.value) return
  const id = meditationId.value, version = epoch
  loadingOlder.value = true
  error.value = ''
  try {
    const data = await api.cyberMeditation(id, { before: historyCursor.value })
    const first = rounds.value[0]?.id
    const at = await anchor(first)
    if (version !== epoch || id !== meditationId.value) return
    const existing = new Set(rounds.value.map(t => t.id))
    following.value = false
    target.value = ''
    scrollTop.value = at?.scrollTop ?? position
    rounds.value.unshift(...restored(data).filter(t => !existing.has(t.id)))
    historyCursor.value = data.next_before || null
    await nextTick()
    const after = await anchor(first)
    if (at && after && version === epoch && id === meditationId.value) scrollTop.value = after.scrollTop + after.top - at.top
  } catch (e) {
    if (version === epoch && id === meditationId.value) error.value = e.message || '无法加载更早消息'
  } finally { loadingOlder.value = false }
}
async function openMeditation(id) {
  if (locked.value) return
  closeSheet()
  if (id === meditationId.value) return
  const version = epoch
  restoring.value = true
  try {
    const data = await api.cyberMeditation(id)
    if (version !== epoch) return
    resetMeditation()
    meditationId.value = data.id
    rounds.value = restored(data)
    historyCursor.value = data.next_before || null
    remember()
    measure()
    jump()
    const last = rounds.value[rounds.value.length-1]
    if (last && ['QUEUED','RUNNING'].includes(last.state)) receiveRound(last, true)
  } catch (e) {
    if (version !== epoch) return
    if ([404,410].includes(e.status) && cacheKey() && !meditationId.value) uni.removeStorageSync(cacheKey())
    error.value = e.message || '打开冥想失败'
  } finally { if (version === epoch) restoring.value = false }
}

async function refresh(capabilityResult) {
  const version = ++epoch
  const previous = capability.value.user_id
  checking.value = true
  try {
    const result = capabilityResult || await api.cyberCapabilities()
    if (version !== epoch) return
    if (result.enabled === false || !result.eligible || previous !== result.user_id) {
      detach()
      resetMeditation()
      meditations.value = []
      ++listVersion
      listLoading.value = false
      sheet.value = sheetError.value = ''
      stopVoice()
      blurInput()
    }
    capability.value = result
    checking.value = false
    if (result.enabled === false || !result.eligible) return
    const key = cacheKey()
    for (const k of uni.getStorageInfoSync?.().keys || []) {
      if (k.startsWith('ocap_cyber_meditation_current:') && k !== key) uni.removeStorageSync(k)
    }
    const stored = key && uni.getStorageSync(key)
    if (!rounds.value.length && stored?.meditation) await openMeditation(stored.meditation)
    measure()
  } catch (e) {
    if (version !== epoch) return
    if (disabledMode.value && e.status !== 401) { checking.value = false; return }
    detach()
    resetMeditation()
    capability.value = { gate:e.status === 401 ? 'EXPIRED' : 'ERROR' }
    checking.value = false
  }
}
async function checkFeature() {
  if (!visible.value || checking.value || checkingFeature) return
  const version = epoch
  checkingFeature = true
  try {
    const result = await api.cyberCapabilities()
    if (version === epoch && visible.value && (result.enabled === false) !== disabledMode.value) await refresh(result)
  } catch { /* Retry on the next visible-page check. */ }
  finally { checkingFeature = false }
}
function authorize() {
  if (!gate.value[3]) return refresh()
  const url = gate.value[3]
  if (capability.value.gate === 'EXPIRED') uni.reLaunch({ url })
  else navigatePortal(url)
}
function browse() { navigatePortal('/pages/info/index') }
function showTopic(index) { topic.value = topics[index]; sheet.value = 'topic' }
function viewSource(row) { source.value = row; sheet.value = 'source' }
function openSource() {
  const url = sourceUrl.value
  if (url) { closeSheet(); navigatePortal(url) }
}
function closeSheet() {
  if (saving.value) return
  if (sheet.value === 'voice') stopVoice()
  sheet.value = sheetError.value = ''
}
function showHistory() {
  if (!allowed.value || locked.value) return
  sheet.value = 'history'
  search.value = ''
  reloadMeditations()
}
watch(search, () => {
  clearTimeout(searchTimer)
  if (sheet.value !== 'history') return
  listVersion++
  searchTimer = setTimeout(() => { if (sheet.value === 'history') reloadMeditations() },250)
})
function reloadMeditations() {
  meditations.value = []
  page = 0
  listVersion++
  listLoading.value = false
  hasMore.value = true
  loadMeditations()
}
async function loadMeditations() {
  if (listLoading.value || !hasMore.value) return
  listLoading.value = true
  sheetError.value = ''
  const version = listVersion
  try {
    const result = await api.cyberMeditations(page + 1, search.value.trim())
    if (version !== listVersion) return
    const seen = new Set(meditations.value.map(row => row.id))
    meditations.value.push(...result.items.filter(row => !seen.has(row.id)))
    page++
    hasMore.value = result.has_more
  } catch (e) {
    if (version === listVersion) sheetError.value = e.message || '无法加载冥想记录'
  } finally { if (version === listVersion) listLoading.value = false }
}
function manage(row) {
  selected.value = row
  name.value = row.title
  sheet.value = 'options'
}
async function saveMeditation() {
  if (saving.value) return
  const id = selected.value.id, version = epoch
  saving.value = true
  sheetError.value = ''
  try {
    if (sheet.value === 'rename') await api.cyberRenameMeditation(id,name.value.trim())
    else {
      await api.cyberRemoveMeditation(id)
      if (version === epoch && meditationId.value === id) { resetMeditation(); remember() }
    }
    if (version === epoch) showHistory()
  } catch (e) {
    if (version === epoch) sheetError.value = e.message || '操作失败，请重试'
  } finally { saving.value = false }
}

const stages = { route:'识别查询目的', plan:'安排查询任务', retrieve:'正在查找小区档案', expert:'主脑正在整理回应', fuse:'汇总证据', review:'审核答复' }
function requestId() { return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => { const r = Math.floor(Math.random() * 16); return (c === 'x' ? r : (r & 3) | 8).toString(16) }) }
function editInquiry(text) {
  inquiry.value = text
  focused.value = true
}
function startInquiry(text) {
  if (locked.value) return
  closeSheet()
  inquiry.value = text
  connect()
}
function connect() {
  if (leaving || locked.value || !allowed.value || !inquiry.value.trim()) return
  const text = inquiry.value.trim()
  if (text.length > 2000) { error.value = '请将问题缩短到 2000 字以内'; return }
  inquiry.value = pendingResponse.value = error.value = ''
  const localKey = requestId()
  rounds.value.push({ id:localKey, localKey, inquiry:text, state:'QUEUED', text:'', sources:[] })
  receiveRound(rounds.value[rounds.value.length-1], false)
}

async function receiveRound(round, resume) {
  const request = { id:resume ? round.id : null, round, channel:null, disconnected:false }
  activeRound = request
  busy.value = true
  jump()
  measure()
  try {
    if (!resume) {
      const result = await api.cyberConnect({ inquiry:round.inquiry, meditation_id:meditationId.value || undefined,
        notice_version:capability.value.notice_version, client_request_id:round.id })
      request.id = result.id
      if (request.disconnected) { round.id = result.id; await api.cyberDisconnect(result.id); return }
      if (activeRound !== request || leaving) return
      round.id = result.id
      meditationId.value = result.meditation_id || meditationId.value
      remember()
    }
    round.process ||= createProcessState(round.id)
    request.channel = receiveResponse(round.id, event => {
      if (leaving || activeRound !== request) return
      const data = event.data
      if (event.type === 'process') {
        round.process = reduceProcess(round.process,event)
        if (data.status === 'RUNNING' && data.stage) round.stage = stages[data.stage] || '主脑正在寻找线索'
      }
      if (event.type === 'progress') { round.state = 'RUNNING'; round.stage = stages[data.stage] || '主脑正在寻找线索' }
      if (event.type === 'draft') pendingResponse.value += data.text
      if (event.type === 'delta' || event.type === 'revision') {
        pendingResponse.value = ''
        round.text = event.type === 'revision' ? data.text : round.text + data.text
      }
      if (event.type === 'sources') round.sources = data.sources
      if (event.type === 'error') {
        round.state = data.state || 'FAILED'
        round.text = pendingResponse.value = ''
        round.sources = []
        round.outcome = 'REJECTED'
      }
      if (event.type === 'done') {
        round.state = data.state || 'COMPLETE'
        round.outcome = data.outcome
        if (round.outcome === 'REJECTED') { round.text = ''; round.sources = [] }
      }
      follow()
    }, undefined, round.last_seq || 0)
    await request.channel.promise
  } catch (e) {
    if (activeRound !== request || leaving) return
    round.state = 'FAILED'
    round.error = e.message || '连接中断，请稍后重连'
    if (e.code === 'CYBER_DISABLED' || (e.status === 403 && e.code === 'CYBER_INELIGIBLE')) refresh()
    if (e.status === 404) { meditationId.value = null; remember() }
  } finally {
    if (activeRound === request) {
      busy.value = false
      activeRound = null
      pendingResponse.value = ''
      follow()
    }
  }
}

function detach() {
  const request = activeRound
  activeRound = null
  busy.value = restoring.value = false
  pendingResponse.value = ''
  request?.channel?.abort()
}
async function disconnect() {
  const request = activeRound
  if (!request) return
  request.disconnected = true
  detach()
  const round = request.round
  if (round.state !== 'COMPLETE') round.state = 'CANCELLED'
  if (round.process) round.process = { ...round.process, terminal:true, events:round.process.events.map(row =>
    ['RUNNING','WAITING','PENDING'].includes(row.status) ? { ...row, status:'CANCELLED', title:row.title.replace(/进行中|等待前序任务|待执行/g,'已停止') } : row) }
  if (request.id) {
    try { await api.cyberDisconnect(request.id) }
    catch { if (!leaving) round.error = '已停止接收，未能确认服务端停止状态' }
  }
}

function stopVoice() {
  voiceGeneration++
  clearInterval(clock)
  transcribing.value = false
  if (recording.value) {
    recording.value = false
    recorder?.stop()
  }
}
function finishVoice() {
  if (!recording.value) return
  clearInterval(clock)
  sheet.value = ''
  recording.value = false
  transcribing.value = true
  recorder.stop()
}
function voiceError(e) {
  const run = voiceRun
  voiceRun = null
  if (!run || leaving || run.generation !== voiceGeneration) return
  clearInterval(clock)
  recording.value = transcribing.value = false
  sheet.value = ''
  error.value = '录音失败，请检查麦克风权限。' + (e.errMsg || e.message || '')
}
async function voiceStopped(result) {
  const run = voiceRun
  voiceRun = null
  const valid = () => !leaving && run && run.generation === voiceGeneration
  if (!valid()) return
  clearInterval(clock)
  recording.value = false
  sheet.value = ''
  transcribing.value = true
  try {
    const output = await cyberTranscribe(result.tempFilePath, capability.value.notice_version)
    if (!valid()) return
    const value = output.text?.trim()
    if (!value) { error.value = '没有听清，请再说一次'; return }
    const combined = [inquiry.value.trim(),value].filter(Boolean).join(' ')
    if (combined.length > 2000) error.value = '转写内容超过字数上限，仅保留前 2000 字，请检查后连接'
    editInquiry(combined.slice(0,2000))
  } catch (e) {
    if (valid()) {
      if (e.code === 'CYBER_DISABLED') refresh()
      else error.value = '语音失败，' + e.message
    }
  } finally { if (valid()) transcribing.value = false }
}
function record() {
  if (leaving || locked.value || !allowed.value) return
  if (voiceRun) { error.value = '录音正在结束，请稍后重试'; return }
  error.value = ''
  voiceRun = { generation: ++voiceGeneration }
  try {
    if (!recorder) {
      recorder = uni.getRecorderManager()
      recorder.onError(voiceError)
      recorder.onStop(voiceStopped)
    }
    sheet.value = 'voice'
    seconds.value = 0
    recording.value = true
    clock = setInterval(() => { seconds.value++ },1000)
    recorder.start({ duration:59000, format:'mp3' })
  } catch (e) { voiceError(e) }
}
onShow(() => {
  visible.value = true
  clearInterval(featureTimer)
  featureTimer = setInterval(checkFeature, 10000)
  return refresh()
})
onHide(() => {
  visible.value = false
  clearInterval(featureTimer)
  checking.value = true
  ++epoch
  ++listVersion
  stopVoice()
  sheet.value = ''
  restoring.value = false
  blurInput()
})
onBeforeUnmount(() => {
  leaving = true
  ++epoch
  ++listVersion
  clearTimeout(scrollTimer)
  clearTimeout(searchTimer)
  clearInterval(featureTimer)
  stopVoice()
  recorder?.offStop?.(voiceStopped)
  recorder?.offError?.(voiceError)
  disconnect()
})
const motion = usePortalMotion('/pages/cyber/index')
</script>
<style scoped>
.cyber {
  --panel:var(--cyber-panel,var(--public-card,var(--surface))); --edge:var(--public-border,var(--line)); --round:20px; --small:13px; --pill:24px;
  --bubble:var(--cyber-bubble,var(--accent)); --bubble-text:var(--on-accent); --glow:var(--cyber-glow,var(--accent));
  position:fixed; top:0; left:0; right:0; display:flex; flex-direction:column; background:var(--cyber-bg,var(--bg));
  font-size:14px; line-height:1.55; color:var(--text); overflow:hidden;
}
.skin-neon { --bubble-text:var(--text); }
.skin-terminal { background-size:24px 24px; --round:5px; --small:4px; --pill:5px; --bubble-text:var(--accent); }
.cy-btn { display:block; min-height:0; background:transparent; font-size:inherit; line-height:1.5; color:inherit; padding:0; margin:0; border-radius:0; border:0; }
.cy-btn::after { border:0; }
.cy-btn[disabled] { opacity:.48; color:var(--muted); background:transparent; }
.charging-mode { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:24px 12px; }
.charging-orb { width:100%; display:flex; justify-content:center; }
.charging-title { margin-top:12px; color:var(--text); text-align:center; }
.nav,.icon-button,.between,.topics,.inspiration,.actions,.connector,.wave { display:flex; align-items:center; }
.between { justify-content:space-between; }
.nav { padding-left:10px; box-sizing:border-box; flex:none; padding-bottom:6px; }
.nav-title { position:absolute; pointer-events:none; left:50%; transform:translateX(-50%); font-size:17px; font-weight:650; }
.icon-button { justify-content:center; width:var(--ui-target); height:var(--ui-target); flex:none; border-radius:var(--pill); }
.menu-icon { width:19px; height:12px; border-top:2px solid; border-bottom:2px solid; }
.menu-icon::after { content:''; display:block; width:14px; height:2px; background:currentColor; margin-top:5px; }
.new-icon { width:15px; height:15px; border:2px solid; border-radius:5px; position:relative; clip-path:polygon(0 0,55% 0,55% 30%,100% 30%,100% 100%,0 100%); }
.nav .cy-btn:nth-child(2)::before { content:''; height:15px; width:3px; border-radius:2px; background:currentColor; transform:translate(4px,-5px) rotate(45deg); position:absolute; }
.meditation-feed,.history-list { flex:1; height:0; min-height:0; }
.meditation-thread { padding:0 var(--ui-gutter); }
#meditation-end { height:1px; }
.older { margin:auto; }
.muted,.desc,.disclaimer,.group-label { color:var(--muted); }
.accent,.link { color:var(--accent-text); }
.link { font-size:13px; padding:10px 0; }
.welcome { min-height:100%; display:flex; flex-direction:column; justify-content:center; padding:10px 16px 16px; box-sizing:border-box; gap:3.7vh; }
.intro,.voice-desc,.clock { text-align:center; }
.skin-terminal .headline::after { content:'_'; color:var(--accent); }
.skin-neon .accent { text-shadow:0 0 16px var(--glow); }
.headline { font-size:25px; font-weight:700; }
.desc { margin-top:6px; font-size:14px; }
.welcome-clue { display:block; }
.box { border-radius:var(--round); background:var(--panel); border:1px solid var(--edge); box-shadow:var(--shadow); }
.inspirations { padding:2px 15px; }
.heading { font-size:16px; font-weight:650; }
.inspiration { justify-content:flex-start; width:100%; min-height:clamp(45px,6.35vh,56px); text-align:left; border-top:1px solid var(--line); gap:10px; }
.grow,.input { flex:1; min-width:0; }
.tile { width:30px; height:30px; line-height:30px; text-align:center; border-radius:var(--small); font-weight:600; background:var(--glass); color:var(--accent-text); }
.tile-1 { background:var(--success-bg); color:var(--success); }
.tile-2 { background:var(--warning-bg); color:var(--warning); }
.gate { padding:18px; }
.gate .primary { margin:16px 0 4px; }
.dock { position:relative; padding:6px 13px 0; }
.topics { justify-content:center; gap:8px; margin-bottom:10px; }
.pill,.latest { font-size:13px; padding:7px 11px; border-radius:var(--pill); border:1px solid var(--edge); background:var(--panel); }
.latest { position:absolute; bottom:100%; left:50%; transform:translateX(-50%); background:var(--overlay); color:var(--accent-text); box-shadow:var(--shadow); }
.connector { gap:6px; background:var(--overlay); border:1px solid var(--edge); padding:6px; border-radius:var(--pill); align-items:flex-end; box-shadow:var(--shadow); }
.input { font-size:15px; line-height:22px; min-height:22px; max-height:88px; padding:8px 0; }
.icon-button.connect { width:auto; padding-inline:12px; white-space:nowrap; }
.icon-button.connect,.primary { background:var(--accent); color:var(--on-accent); }
.icon-button.connect[disabled] { background:var(--glass); color:var(--muted); }
.disclaimer { font-size:11px; text-align:center; padding:6px 0 8px; }
.sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
.mic { width:6px; height:11px; border:2px solid; border-radius:6px; transform:translateY(-3px); }
.mic::before { content:''; display:block; width:14px; height:9px; border:2px solid; border-radius:0 0 12px 12px; border-top:0; transform:translate(-6px,6px); }
.mic::after { content:''; display:block; height:4px; width:2px; background:currentColor; transform:translate(2px,5px); }
.mask { position:fixed; top:0; bottom:0; left:0; right:0; background:var(--cyber-scrim); z-index:30; display:flex; align-items:flex-end; }
.sheet { box-sizing:border-box; width:100%; max-height:85vh; overflow:auto; padding:12px 18px calc(20px + env(safe-area-inset-bottom)); border-radius:var(--round) var(--round) 0 0; background:var(--overlay); overflow-wrap:anywhere; }
.sheet>.between { margin-bottom:12px; }
.report-detail { height:52vh; }
.sheet .desc { margin-bottom:18px; }
.primary,.actions .cy-btn { padding:12px; border-radius:var(--small); font-weight:600; }
.actions { gap:10px; }
.actions button { flex:1; }
.actions .cy-btn:first-child { background:var(--glass); }
.drawer { height:100%; max-height:100%; width:85%; display:flex; flex-direction:column; padding-top:calc(45px + env(safe-area-inset-top)); border-radius:0 var(--round) var(--round) 0; animation:slide .2s ease-out; }
@keyframes slide { from { transform:translateX(-90%) } }
.field { width:100%; box-sizing:border-box; font-size:14px; padding:12px; margin:12px 0; border-radius:var(--small); background:var(--glass); border:1px solid var(--line); }
.group-label { font-size:12px; margin-top:12px; }
.history-row { border-radius:var(--small); padding:0 6px; }
.history-row.active { background:var(--glass); color:var(--accent-text); }
.history-row .grow { text-align:left; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; padding:11px 0; }
.error { padding:10px; background:var(--warning-bg); color:var(--warning); margin:6px 0; border-radius:var(--small); font-size:13px; }
.clock { font-size:24px; font-weight:650; font-variant-numeric:tabular-nums; }
.wave { justify-content:center; height:82px; gap:4px; }
.wave view { width:3px; height:58px; background:var(--accent); animation:wave .9s infinite alternate ease-in-out; }
@keyframes wave { from { transform:scaleY(.09) } to { transform:scaleY(.95) } }
@media (max-height:750px) {
  .welcome { gap:14px; padding-block:6px; }
  .headline { font-size:22px; }
  .desc { font-size:13px; margin-top:2px; }
  .inspiration { min-height:43px; }
}
@media (max-width:350px) {
  .cyber-greeting { font-size:20px; }
  .pill { padding:6px; font-size:12px; }
  .welcome,.meditation-thread,.inspirations { padding-left:10px; padding-right:10px; }
  .inspiration { font-size:13px; gap:6px; }
}
@media (prefers-reduced-motion:reduce) { .wave view,.drawer { animation:none; } }
</style>
