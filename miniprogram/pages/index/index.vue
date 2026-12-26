<template>
  <ThemeRoot :motion="motion">
    <view v-if="!ready" class="home-placeholder" aria-label="正在加载首页">
      <image class="placeholder-hero" :src="'/static/login/' + theme.current + '-scene.jpg'" mode="aspectFill" />
      <view class="placeholder-row" /><view class="placeholder-row" />
    </view>
    <view v-else class="home-grid">
      <view class="dashboard-tools">
        <view class="dashboard-brand" aria-label="赛博红枫" role="img">
          <image class="dashboard-name" :src="theme.current === 'bento' ? '/static/login/name-dark.png' : '/static/login/name-light.png'" mode="aspectFit" aria-hidden="true" />
        </view>
        <view class="inbox-bell" role="button" :aria-label="'消息中心，待办 ' + inbox.total + ' 条'" @click="sheet = 'center'">
          <view class="bell-shape" />
          <text v-if="inbox.total" class="desk-badge">{{ inbox.total > 99 ? '99+' : inbox.total }}</text>
        </view>
      </view>
      <view class="card home-hero" :class="{ 'is-paused': !mapleVisible }">
        <image class="welcome-scene" :src="'/static/login/' + theme.current + '-scene.jpg'"
               :mode="theme.current === 'terminal' ? 'scaleToFill' : 'aspectFill'" aria-hidden="true" />
        <view class="welcome-light" aria-hidden="true" />
        <view v-if="theme.current === 'terminal'" class="welcome-scan" aria-hidden="true" />
        <view class="welcome-maple" :class="{ 'maple-paused': !mapleVisible, 'maple-terminal': theme.current === 'terminal' }" aria-hidden="true">
          <CyberMaple :theme="theme.current" :paused="!mapleVisible" />
        </view>
        <HomeWeather :nickname="auth.me?.profile?.nickname || '业主'" @tick="now = $event">
          <template #avatar>
            <view class="profile-link" role="button" aria-label="我的" @click="go('/pages/me/index')">
              <image class="avatar" mode="aspectFill" :src="avatar || icon('user')" @error="avatar = ''" />
            </view>
          </template>
          <view class="home-identity">
            当前身份：{{ identityText }}
            <text v-if="meError" class="link" @click="load">重试</text>
            <text v-else-if="auth.isGuest" class="link" @click="go('/pages/units/index')">去认证</text>
          </view>
        </HomeWeather>
      </view>

      <view v-if="!meError && auth.isCommittee" class="card home-management">
        <view class="title">业委会工作台</view>
        <view class="desk-grid">
          <view v-for="tool in tools" :key="tool.key" class="desk-item" role="button" @click="go(tool.url)">
            <view class="desk-tile" :class="'desk-' + tool.key">
              <image class="desk-icon" :src="'/static/dashboard/' + tool.key + '.svg'" mode="aspectFit" />
              <text v-if="tool.key === 'approval' && tasksCount" class="desk-badge">{{ tasksCount > 99 ? '99+' : tasksCount }}</text>
            </view>
            {{ tool.label }}
          </view>
        </view>
      </view>

      <view v-if="inbox.total || inboxError" class="card home-actions">
        <view class="card-head">
          <view class="action-head">我的待办</view><text class="total">{{ inbox.total }}</text>
          <text v-if="inbox.total" class="link" role="button" @click="showAll('all')">查看全部 ›</text>
        </view>
        <InboxList v-if="inbox.total" :box="inbox" :limit="3" @open="openItem" />
        <view v-if="inboxError" class="muted" @click="load">部分待办加载失败，<text class="link">重试</text></view>
      </view>

      <view class="card home-feed">
        <view class="card-head">
          <image class="section-icon" :src="icon('doc')" aria-hidden="true" />
          <view class="feed-tab" :class="{ selected: !showResolutions }" role="button" @click="showResolutions = false">信息公开</view>
          <view class="feed-tab" :class="{ selected: showResolutions }" role="button" @click="showResolutions = true">公开决议</view>
          <text class="link" @click="go(showResolutions ? '/pages/resolutions/index' : '/pages/info/index')">查看全部 ›</text>
        </view>
        <view v-if="!showResolutions" class="home-info">
          <view v-if="infoError" class="home-empty muted">公告加载失败，<text class="link" @click="reloadInfo">重试</text></view>
          <view v-else-if="!infoPosts.length" class="home-empty muted">{{ infoLoaded ? '暂无公告' : '正在加载…' }}</view>
          <view v-for="item in infoPosts" :key="item.id" class="story" @click="go('/pages/info/detail?id=' + item.id)">
            <view class="story-body">
              <view class="story-title"><text v-if="item.important" class="story-priority">重要</text>{{ item.displayTitle }}</view>
              <view class="story-meta"><text v-if="item.publication?.author" class="story-author">{{ item.publication.author }}</text>{{ formatDateTime(item.published_at) }}</view>
            </view>
            <view v-if="item.cover && item.publication.image_version" class="story-cover">
              <CachedImage priority :src="item.cover" :version="item.publication.image_version" />
            </view>
            <image v-else-if="item.cover" class="story-cover" :src="item.cover" mode="aspectFill" lazy-load />
          </view>
        </view>
        <view v-else class="home-latest">
          <view v-if="resolutionError" class="home-empty muted" @click="go('/pages/resolutions/index')">加载失败，进入公开决议重试 ›</view>
          <view v-else-if="!publicFeed.length" class="home-empty muted">{{ resolutionsLoaded ? '暂无公开决议' : '正在加载…' }}</view>
          <view v-for="item in publicFeed" :key="item.key" class="story" @click="go(item.to)">
            <view class="story-body">
              <view class="story-title">{{ item.title }}</view>
              <view class="story-meta"><text class="story-author">{{ item.source === 'REPRESENTATIVE' ? '业主代表决议' : '业委会决议' }}</text>{{ formatDateTime(item.sortAt) }}</view>
            </view>
            <text class="muted">›</text>
          </view>
        </view>
      </view>

      <view class="card home-accounts">
        <view class="card-head" @click="go('/pages/reports/index')">
          <view class="line-icon wallet-icon" /><view class="title">财务公开</view>
          <text class="link">查看全部 ›</text>
        </view>
        <view v-if="accountsError" class="muted">加载失败<text class="link" @click="loadAccounts"> 重试</text></view>
        <view v-else-if="!accountsLoaded" class="muted">正在加载…</view>
        <block v-else>
          <view @click="go('/pages/reports/index')">
            <view class="label">账户总余额（元）<text v-if="asOf"> · 截至 {{ asOf }}</text></view>
            <view class="stat-value">¥{{ money(accountsTotal) }}</view>
          </view>
          <block v-if="showAccountDetails && accounts.length">
            <view v-if="hasActivity" class="cashflow">
              <view class="cash-column">本月收入<view class="money-in">+{{ money(trend.month_income) }}</view></view>
              <view class="cash-column">本月支出<view class="money-out">−{{ money(trend.month_expense) }}</view></view>
            </view>
            <view v-else-if="hasMonthly" class="cashflow">本月暂无收支{{ recent.length ? '，最近一笔交易发生于 ' + recent[0].occurred_on : '' }}。</view>
            <view class="account-toggle" role="button" :aria-expanded="expanded" @click="expanded = !expanded">
              <view class="card-head">账户构成<text class="link">{{ expanded ? '收起 ⌃' : accounts.length + ' 个账户 ⌄' }}</text></view>
              <block v-if="shares.length">
                <view class="fund-bar">
                  <view v-for="part in shares" :key="part.id" :class="part.tone" :style="{ width: part.width }" />
                </view>
                <view class="fund-labels">
                  <view v-for="part in shares" :key="part.id"><text class="fund-dot" :class="part.tone" />{{ part.name }} {{ part.percent }}</view>
                </view>
              </block>
            </view>
            <block v-if="expanded">
              <view v-for="account in accounts" :key="account.id" class="story" @click="go('/pages/reports/index?account_id=' + account.id)">
                <view class="story-body">{{ account.name }}<view v-if="expanded && account.account_no" class="muted">{{ account.account_no }}</view></view>
                <text>¥{{ money(account.balance) }} ›</text>
              </view>
            </block>
            <view v-if="recent.length" class="recent-heading">最近收支</view>
            <view v-for="entry in recent" :key="entry.id" class="story transaction" @click="go('/pages/reports/index?account_id=' + entry.accountId)">
              <text class="muted">{{ entry.date }}</text>
              <view class="story-body story-title">{{ entry.summary || entry.accountName }}</view>
              <text :class="entry.direction === 'INCOME' ? 'money-in' : 'money-out'">{{ entry.direction === 'INCOME' ? '+' : '−' }}{{ money(entry.amount) }}</text>
            </view>
          </block>
          <view v-else class="muted">{{ showAccountDetails ? '暂无账户' : '点击查看全部收支' }}</view>
        </block>
      </view>

      <view class="card home-poll">
        <view class="card-head">
          <view class="line-icon vote-icon" /><view class="title">{{ POLLS_TITLE }}</view>
          <text v-if="poll || pollError" class="link" @click="go('/pages/polls/index?kind=SURVEY')">查看全部 ›</text>
          <text v-else-if="hasHistory" class="link" @click="go('/pages/polls/index?kind=SURVEY&status=CLOSED')">历史记录 ›</text>
          <text v-else-if="auth.isChairOrVice && pollsLoaded" class="link" @click="go('/pages/polls/index?create=1')">发起意见收集 ›</text>
        </view>
        <view v-if="pollError" class="muted">意见收集加载失败，<text class="link" @click="load">重试</text></view>
        <view v-else-if="!poll" class="muted">{{ pollsLoaded ? '暂无进行中的意见收集' : '正在加载…' }}</view>
        <view v-else class="story" @click="openPoll">
          <view class="story-body">
            <view class="story-title">{{ poll.title }}</view>
            <view v-if="poll.deadline" class="story-meta">
              <text :class="{ 'money-out': urgent }">{{ remaining }}</text>{{ formatDateTime(poll.deadline) }} 截止
            </view>
          </view>
          <button v-if="canFill(poll)" class="btn btn--compact">参与填写</button>
          <text v-else class="link">{{ poll.responded ? '已参与' : '查看详情' }} ›</text>
        </view>
      </view>

      <view v-if="unitRows.length" class="card home-property">
        <view class="home-housing" @click="go('/pages/units/index')">
          <view class="card-head">
            <image class="section-icon" :src="icon('home')" aria-hidden="true" />
            <view class="title">我的房屋</view><text class="link">共 {{ unitRows.length }} 套 ›</text>
          </view>
          <view class="property-row muted">{{ unitRows[0].specific_part || '房屋' }} · {{ unitRows[0].role_label || identityText }}</view>
        </view>
      </view>
    </view>
    <PortalDialog v-if="ready && (sheet === 'center' || sheet === 'list')" :open="true" label="消息中心" @close="sheet = ''">
      <view class="inbox-sheet">
        <view class="card-head">
          <view class="title">{{ sheet === 'center' ? '消息中心' : '全部待办' }} · {{ inbox.total }}</view>
          <text class="link" role="button" @click="sheet = ''">关闭</text>
        </view>
        <view v-if="!inbox.total && !inboxError" class="muted">{{ inboxLoading ? '正在加载…' : '暂无待处理事项' }}</view>
        <block v-if="sheet === 'center'">
          <view v-for="group in categories" :key="group.key" class="inbox-group" role="button" @click="showAll(group.key)">
            <text class="group-dot" :class="'dot-' + group.key" />{{ group.name }}<text class="link">{{ group.count }} ›</text>
          </view>
          <view v-if="inbox.total" class="inbox-all" role="button" @click="showAll('all')">查看全部待办 →</view>
        </block>
        <InboxList v-else :box="inbox" :initial="filter" @open="openItem" />
        <view v-if="inboxError" class="muted" @click="load">部分待办加载失败，<text class="link">重试</text></view>
      </view>
    </PortalDialog>
    <PortalDialog v-if="ready && showPhoneGuide" :open="true" label="绑定手机号" @close="showPhoneGuide = false">
      <view class="phone-guide">
        <view class="ui-heading">绑定手机号</view>
        <view class="phone-guide-note">绑定手机号，发现你的社区身份</view>
        <view class="phone-benefit"><text aria-hidden="true">✓</text>自动识别身份标识</view>
        <view class="phone-benefit"><text aria-hidden="true">✓</text>支持手机号验证码登录</view>
        <button class="btn phone-bind" @click="bindPhone">立即绑定</button>
        <button class="btn btn--secondary phone-skip" @click="showPhoneGuide = false">稍后再说</button>
      </view>
    </PortalDialog>
  </ThemeRoot>
</template>

<script setup>
import InboxList from '@/components/InboxList.vue'
import { buildInbox, committeeInbox } from '../../../shared/inbox.mjs'
import CyberMaple from '@/components/CyberMaple.vue'
import { computed, ref } from 'vue'
import { onShareAppMessage, onShareTimeline, onHide, onReady, onShow, onPullDownRefresh } from '@dcloudio/uni-app'
import { homeModule, invalidate } from '@/utils/sessionCache'
import { newsWindow } from '@/utils/contentCache'
import { usePageShare } from '@/utils/usePageShare'
import { POLLS_TITLE } from '../../../shared/portal-titles.mjs'
import ThemeRoot from '@/components/ThemeRoot.vue'
import PortalDialog from '@/components/PortalDialog.vue'
import { usePortalMotion } from '@/utils/portalMotion'
import HomeWeather from '@/components/HomeWeather.vue'
import CachedImage from '@/components/CachedImage.vue'
import { avatarFile } from '@/utils/imageCache'
import { navigatePortal as go } from '@/utils/menu'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { getToken, mediaUrl, redirectToLogin } from '@/utils/http'
import { formatDateTime } from '@/utils/labels'

const sharePage = usePageShare('home')
onShareAppMessage(sharePage.message)
onShareTimeline(sharePage.timeline)

const auth = useAuthStore()
const showPhoneGuide = ref(false)
function bindPhone() {
  showPhoneGuide.value = false
  go('/pages/phone/index')
}
const theme = useThemeStore()
const mapleVisible = ref(true)
onHide(() => { mapleVisible.value = false })
onShow(() => { mapleVisible.value = true })
const ready = ref(false)
const now = ref(Date.now())
const meError = ref(false)
const showResolutions = ref(false)
const infoError = ref(false)
const infoPosts = ref([])
const resolutions = ref([])
const resolutionError = ref(false)
const polls = ref([])
const accounts = ref([])
const accountsTotal = ref('0.00')
const accountsError = ref(false)
const accountsLoaded = ref(false)
const infoLoaded = ref(false)
const resolutionsLoaded = ref(false)
const expanded = ref(false)
const trend = ref(null)
const work = ref({})
const pendingReview = ref(0)
const housingUnits = ref([])
const sheet = ref('')
const filter = ref('all')
const inboxError = ref(false)
const inboxLoading = ref(false)
const inbox = computed(() => buildInbox(meError.value ? {} : {
  ...work.value, committee: auth.isCommittee, representative: auth.isRepresentative,
  reviews: auth.hasOwnerUnit ? pendingReview.value : 0, units: housingUnits.value,
  polls: polls.value, now: now.value
}))
const categories = computed(() => inbox.value.groups.slice(1))
const tasksCount = computed(() => categories.value.find(g => g.key === 'approval')?.count || 0)
function showAll(key) {
  filter.value = key
  sheet.value = 'list'
}
function openItem(url) {
  sheet.value = ''
  go(url)
}
const showAccountDetails = computed(() => !meError.value && Boolean(auth.me?.identities) && !auth.isGuest)
const icon = name => '/static/navigation/' + name + '-' + theme.current + '-active.png'
const avatar = ref('')
let avatarSource
function loadAvatar(token) {
  const source = auth.me?.profile?.avatar_url
  if (source === avatarSource && avatar.value) return
  avatarSource = source
  avatar.value = ''
  if (!source) return
  if (/^https?:\/\//i.test(source)) {
    avatar.value = source
    return
  }
  avatarFile(source).then(file => {
    if (getToken() === token && avatarSource === source) avatar.value = file
  })
}
const rows = data => Array.isArray(data) ? data : data?.results || []

const publicFeed = computed(() => resolutions.value.map(r => ({
  key: (r.source || 'COMMITTEE') + r.id,
  source: r.source,
  sortAt: r.sort_at || r.decided_at || r.created_at,
  title: r.title,
  to: (r.source === 'REPRESENTATIVE' ? '/pages/polls/detail?id=' : '/pages/resolutions/detail?id=') + r.id
})))

const identityText = computed(() => {
  if (meError.value) return '加载失败，请重试'
  if (auth.me) return auth.identitySummary.label // C-34 / ADR-080：单一最高身份，与 Web、管理端同口径
  return '加载中…'
})
const unitRows = computed(() => meError.value ? [] : auth.me?.identities?.units || [])
const tools = [
  { key: 'approval', label: '审批中心', url: '/pages/approvals/index' },
  { key: 'income', label: '收入管理', url: '/pages/finance/index' },
  { key: 'claim', label: '报销与备用金', url: '/pages/claims/index' },
  { key: 'upload', label: '历史支出导入', url: '/pages/finance/index?kind=history' }
]
const pollsLoaded = ref(false)
const pollError = ref(false)
const historyAvailable = ref(false)
const hasHistory = computed(() => historyAvailable.value || polls.value.some(p =>
  p.kind === 'SURVEY' && (p.status === 'CLOSED' || Date.parse(p.deadline) <= now.value)))
const active = computed(() => polls.value.filter(p => p.status === 'OPEN' &&
  !(Date.parse(p.deadline) <= now.value)).sort((a,b) => Date.parse(a.deadline) - Date.parse(b.deadline)))
const surveys = computed(() => active.value.filter(p => p.kind === 'SURVEY'))
const canFill = p => !meError.value && p.can_respond && !p.responded
const pendingSurveys = computed(() => surveys.value.filter(canFill))
const poll = computed(() => pendingSurveys.value[0] || surveys.value[0])
const openPoll = () => go('/pages/polls/detail?id=' + poll.value.id)
const timeLeft = computed(() => Date.parse(poll.value?.deadline) - now.value)
const urgent = computed(() => timeLeft.value < 86400000)
const remaining = computed(() => urgent.value ? '不足 24 小时' : '剩余 ' + Math.floor(timeLeft.value / 86400000) + ' 天')

function money(value) {
  const [whole, fraction = ''] = String(value).split('.')
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '.' + fraction.padEnd(2, '0')
}
const hasMonthly = computed(() => trend.value?.month_income != null && trend.value?.month_expense != null)
const hasActivity = computed(() => hasMonthly.value && (Number(trend.value.month_income) > 0 || Number(trend.value.month_expense) > 0))
const asOf = computed(() => showAccountDetails.value ? trend.value?.daily?.slice(-1)[0]?.date : '')
const shares = computed(() => {
  const total = Number(accountsTotal.value)
  if (!(total > 0) || accounts.value.some(a => !(Number(a.balance) >= 0))) return []
  const parts = [...accounts.value].sort((a,b) => Number(b.balance) - Number(a.balance))
  if (parts.length > 3) {
    const rest = parts.splice(2)
    parts.push({ id: 'other', name: '其他', balance: rest.reduce((sum,a) => sum + Number(a.balance), 0) })
  }
  return parts.map((a,i) => {
    const ratio = Number(a.balance) * 100 / total
    return { ...a, tone: 'fund-' + i, width: ratio + '%', percent: ratio > 0 && ratio < 1 ? '<1%' : Math.round(ratio) + '%' }
  })
})
const recent = computed(() => accounts.value.flatMap(a => (a.recent_entries || []).map(entry => ({
  ...entry, accountId: a.id, accountName: a.name,
  date: entry.occurred_on.slice(5).replace('-', '/')
}))).sort((a,b) => b.occurred_on.localeCompare(a.occurred_on) || b.id - a.id).slice(0, 2))

async function loadAccounts(sync) {
  const token = getToken()
  try {
    const data = await homeModule('finance', sync, 30, () =>
      api.accounts({ status: 'ENABLED', recent: showAccountDetails.value ? 2 : 0, trend: showAccountDetails.value ? 1 : 0 }))
    if (getToken() !== token) return
    accounts.value = showAccountDetails.value ? data?.accounts || [] : []
    trend.value = showAccountDetails.value ? data?.trend : null
    accountsTotal.value = data?.total_balance ?? '0.00'
    accountsError.value = false
    accountsLoaded.value = true
  } catch {
    if (getToken() !== token) return
    accounts.value = []
    trend.value = null
    accountsError.value = true
  }
}

async function reloadInfo(sync, force = false) {
  const token = getToken()
  try {
    const data = await homeModule('info', sync, 300, () => newsWindow('home', { page_size: 3 }, force, sync?.info))
    if (getToken() !== token) return
    // 仅识别发布者明确写入标题的标记，不从正文推断重要程度。
    const marker = /^(?:【重要】|\[重要\])\s*/
    infoPosts.value = rows(data).slice(0, 3).map(item => {
      const cover = item.publication?.cover_thumbnail_url || item.publication?.cover_url
      const title = item.title || ''
      return { ...item, important: marker.test(title), displayTitle: title.replace(marker, ''), cover: cover ? mediaUrl(cover) : '' }
    }).sort((a, b) => Number(b.important) - Number(a.important))
    infoError.value = false
    infoLoaded.value = true
  } catch {
    if (getToken() !== token) return
    infoPosts.value = []
    infoError.value = true
  }
}

let loading
let activeToken
function load(force = false) {
  const token = getToken()
  now.value = Date.now()
  if (!token) {
    ready.value = false
    activeToken = null
    redirectToLogin()
    return
  }
  if (activeToken === token && loading) return loading
  if (activeToken !== token) {
    showPhoneGuide.value = false
    ready.value = false
    infoLoaded.value = accountsLoaded.value = resolutionsLoaded.value = false
    avatar.value = ''
    expanded.value = false
    accounts.value = []
    trend.value = null
    work.value = {}
    housingUnits.value = []
    sheet.value = ''
    inboxError.value = false
    polls.value = []
    historyAvailable.value = false
    pollsLoaded.value = false
    pollError.value = false
    infoPosts.value = []
    resolutions.value = []
    accountsTotal.value = '0.00'
    pendingReview.value = 0
    showResolutions.value = false
  }
  activeToken = token
  loading = loadHome(token, force === true).finally(() => { if (activeToken === token) loading = null })
  return loading
}

async function loadHome(token, force) {
  const oldScope = auth.sync?.permissions
  try {
    await auth.fetchMe('home')
    meError.value = false
  } catch { meError.value = true }
  if (getToken() !== token) return
  const sync = meError.value ? null : auth.sync
  if (meError.value || (oldScope && oldScope !== sync?.permissions)) {
    accounts.value = []
    accountsLoaded.value = false
    accountsTotal.value = '0.00'
    polls.value = []
    pollsLoaded.value = false
    trend.value = null
    work.value = {}
    housingUnits.value = []
    pendingReview.value = 0
    sheet.value = ''
    avatar.value = ''
  }
  if (sync && 'theme' in sync && theme.current !== sync.theme) theme.reconcileAfterLogin(sync)
  if (!meError.value) loadAvatar(token)
  if (auth.me?.profile?.phone) showPhoneGuide.value = false
  inboxLoading.value = true
  ready.value = true
  // 每块完成即展示，避免慢速审批或房屋接口拖住决议和调查。
  const [, , housingResult, taskResult] = await Promise.allSettled([
    homeModule('resolutions', sync, 300, () => api.resolutions('public', { discovery: 1, page_size: 3 }))
      .then(data => {
        if (getToken() !== token) return
        resolutions.value = rows(data).slice(0, 3)
        resolutionsLoaded.value = true
        resolutionError.value = false
      }).catch(() => {
        if (getToken() !== token) return
        resolutions.value = []
        resolutionError.value = true
      }),
    homeModule('polls', sync, 30, () => api.polls({ home: 1 }))
      .then(data => {
        if (getToken() !== token) return
        polls.value = rows(data)
        pollsLoaded.value = true
        pollError.value = false
        historyAvailable.value = !!data?.has_history
      }).catch(() => {
        if (getToken() !== token) return
        polls.value = []
        pollError.value = true
      }),
    !meError.value && auth.hasOwnerUnit ? homeModule('housing', sync, 30, () => api.housing()) : null,
    !meError.value && auth.isCommittee ? homeModule('approvals', sync, 15, () => committeeInbox(api)) : null,
    reloadInfo(sync, force), loadAccounts(sync)
  ])
  if (getToken() !== token) return
  inboxLoading.value = false
  work.value = taskResult.value || {}
  inboxError.value = !meError.value && (pollError.value || taskResult.status === 'rejected' ||
    !!work.value.failed || housingResult.status === 'rejected')
  housingUnits.value = housingResult.value?.units || []
  pendingReview.value = Number(housingResult.value?.pending_review_count) || 0
}

// 冷启动时先让微信完成首页路由，避免登录 reLaunch 与 appLaunch 重叠。
let pageReady = false
onShow(() => {
  if (pageReady) return load()
})
onReady(() => {
  pageReady = true
  const initialLoad = load()
  // 只在登录后首次打开首页时消费，切换标签、刷新和从绑定页返回均不再提示。
  showPhoneGuide.value = auth.pendingPhoneGuide
  auth.pendingPhoneGuide = false
  return initialLoad
})
const motion = usePortalMotion('/pages/index/index')
onPullDownRefresh(async () => {
  try {
    if (loading) await loading
    invalidate()
    await load(true)
  } finally { uni.stopPullDownRefresh() }
})
</script>

<style src="../../theme/welcome-layout.css"></style>
<style scoped>
.home-placeholder { padding: 22px 16px }
.placeholder-hero,.placeholder-row { display:block; width:100%; height:150px; background:var(--surface); border-radius:var(--ui-radius); margin-bottom:16px }
.placeholder-row { height:106px }
.inbox-bell { position:relative; margin-left:auto; width:40px; height:40px; display:flex; align-items:center; justify-content:center }
.inbox-bell .desk-badge { position:absolute; top:0; right:-3px }
.bell-shape { width:13px; height:14px; border:2px solid currentColor; border-radius:10px 10px 2px 2px; position:relative }
.bell-shape::before,.bell-shape::after { content:''; position:absolute; left:50%; transform:translateX(-50%); background:currentColor; border-radius:4px; width:5px; height:2px }
.bell-shape::before { top:-4px }
.bell-shape::after { bottom:-6px }
.inbox-sheet { padding:18px; background:var(--surface); color:var(--text); max-height:72vh; overflow-y:auto }
.inbox-sheet .card-head,.inbox-group { display:flex; align-items:center; gap:10px; min-height:44px }
.inbox-group { border-top:1px solid var(--line); font-size:15px }
.group-dot.dot-approval { background:var(--warning) }
.group-dot.dot-advance,.group-dot.dot-survey { background:var(--success) }
.group-dot.dot-review { background:var(--muted) }
.group-dot { background-color:var(--accent); width:9px; height:9px; border-radius:50% }
.inbox-sheet .link,.home-actions .link { margin-left:auto }
.inbox-all { text-align:center; color:var(--accent-text); padding:14px 0 2px }
.home-actions .total { color:var(--accent-text); font-size:14px; font-weight:600 }

.phone-guide { padding:24px 20px 16px; background:var(--ui-paper); color:var(--text); border-radius:var(--ui-radius); }
.phone-guide-note { margin:6px 0 18px; color:var(--muted); font-size:var(--ui-body); }
.phone-benefit { display:flex; align-items:center; gap:10px; min-height:32px; font-size:var(--ui-body); }
.phone-benefit text { color:var(--accent-text); font-weight:700; }
.phone-guide .phone-bind { margin-top:22px; }
.phone-guide .phone-skip { margin-top:8px; background:transparent; color:var(--muted); border:0; }
</style>
