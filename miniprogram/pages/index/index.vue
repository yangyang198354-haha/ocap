<template>
  <ThemeRoot>
    <view v-if="ready" class="home-grid">
      <view class="dashboard-tools">
        <view class="dashboard-brand" aria-label="赛博红枫" role="img">
          <image class="dashboard-leaf" src="/static/login/neon-maple.png" mode="aspectFit" aria-hidden="true" />
          <image class="dashboard-name" :src="theme.current === 'bento' ? '/static/login/name-dark.png' : '/static/login/name-light.png'" mode="aspectFit" aria-hidden="true" />
        </view>
        <view class="theme-switch" role="button" aria-label="切换界面风格" @click="chooseTheme">
          <view class="palette" />界面风格
        </view>
        <view v-if="reviewCount" class="notice" role="button" aria-label="待我确认的同住人申请" @click="go(reviewUrl)">
          <view class="bell" />
        </view>
        <view class="profile-link" role="button" aria-label="我的" @click="go('/pages/me/index')">
          <image class="avatar" mode="aspectFill" :src="avatar || icon('user')" @error="avatar = ''" />
        </view>
      </view>
      <view class="card home-hero">
        <image class="welcome-scene" :src="'/static/login/' + theme.current + '-scene.jpg'"
               :mode="theme.current === 'terminal' ? 'scaleToFill' : 'aspectFill'" aria-hidden="true" />
        <view class="welcome-light" aria-hidden="true" />
        <view v-if="theme.current === 'terminal'" class="welcome-scan" aria-hidden="true" />
        <HomeWeather :nickname="auth.me?.profile?.nickname || '业主'" @tick="now = $event">
          <view class="home-identity">
            当前身份：{{ identityText }}
            <text v-if="meError" class="link" @click="load">重试</text>
            <text v-else-if="auth.isGuest" class="link" @click="go('/pages/units/index')">去认证</text>
          </view>
        </HomeWeather>
      </view>

      <view class="card home-feed">
        <view class="card-head">
          <image class="section-icon" :src="icon('doc')" aria-hidden="true" />
          <view class="feed-tab" :class="{ selected: !showResolutions }" role="button" @click="showResolutions = false">信息公开</view>
          <view class="feed-tab" :class="{ selected: showResolutions }" role="button" @click="showResolutions = true">公开决议 · {{ publicFeed.length }}</view>
          <text class="link" @click="go(showResolutions ? '/pages/resolutions/index' : '/pages/info/index')">查看全部 ›</text>
        </view>
        <view v-if="!showResolutions" class="home-info">
          <view v-if="infoError" class="home-empty muted">公告加载失败，<text class="link" @click="reloadInfo">重试</text></view>
          <view v-else-if="!infoPosts.length" class="home-empty muted">暂无公告</view>
          <view v-for="item in infoPosts" :key="item.id" class="story" @click="go('/pages/info/detail?id=' + item.id)">
            <image v-if="item.cover" class="story-cover" :src="item.cover" mode="aspectFill" lazy-load />
            <view class="story-body">
              <view class="story-title">{{ item.title }}</view>
              <view class="story-meta"><text v-if="item.publication?.author" class="story-author">{{ item.publication.author }}</text>{{ formatDateTime(item.published_at) }}</view>
            </view>
            <text class="muted">›</text>
          </view>
        </view>
        <view v-else class="home-latest">
          <view v-if="!publicFeed.length" class="home-empty muted">暂无公开决议</view>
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
          <text class="link">财务报表 →</text>
        </view>
        <view v-if="accountsError" class="muted">加载失败<text class="link" @click="loadAccounts"> 重试</text></view>
        <block v-else>
          <view @click="go('/pages/reports/index')">
            <view class="label">启用账户合计</view>
            <view class="stat-value">¥{{ formattedTotal }}</view>
          </view>
          <block v-if="showAccountDetails && accounts.length">
            <BalanceTrend v-if="trend?.daily?.length >= 2" :trend="trend" />
            <view class="account-toggle" role="button" :aria-expanded="expanded" @click="expanded = !expanded">
              {{ expanded ? '▾' : '▸' }} 查看 {{ accounts.length }} 个账户
            </view>
            <block v-if="expanded">
              <view v-for="account in accounts" :key="account.id" class="story" @click="go('/pages/reports/index?account_id=' + account.id)">
                <view class="story-body">{{ account.name }}<view v-if="account.account_no" class="muted">{{ account.account_no }}</view></view>
                <text>¥{{ account.balance }}</text>
              </view>
            </block>
          </block>
          <view v-else class="muted">{{ showAccountDetails ? '暂无账户' : '明细请查看财务报表' }}</view>
        </block>
      </view>

      <view class="card home-poll">
        <view class="card-head">
          <view class="line-icon vote-icon" /><view class="title">{{ POLLS_TITLE }} · {{ openPolls.length }}</view>
          <text class="link" @click="go('/pages/polls/index')">查看全部 →</text>
        </view>
        <view v-if="!poll" class="home-empty">
          <view class="muted">暂无进行中的投票</view>
          <text class="link" @click="go('/pages/polls/index')">查看历史 →</text>
        </view>
        <block v-else>
          <view class="home-poll-title" @click="openPoll">{{ poll.title }}</view>
          <view class="muted">{{ poll.kind === 'REP_VOTE' ? '业主代表投票' : '调查' }}<text v-if="poll.deadline">　截止 {{ formatDateTime(poll.deadline) }}</text></view>
          <view v-if="elapsed !== null" class="poll-progress">
            时间进度 {{ elapsed }}%
            <view class="poll-track"><view class="poll-value" :style="{ width: elapsed + '%' }" /></view>
          </view>
          <view v-if="countdown" class="home-countdown">
            <text class="digit">{{ countdown.days }}</text>天
            <text class="digit">{{ countdown.hours }}</text>时
            <text class="digit">{{ countdown.minutes }}</text>分
          </view>
          <button class="btn" @click="openPoll">{{ elapsed === 100 ? '查看详情' : '立即参与' }} ↗</button>
        </block>
      </view>

      <view v-if="unitRows.length" class="card home-property">
        <view class="home-housing" @click="go('/pages/units/index')">
          <view class="card-head">
            <image class="section-icon" :src="icon('home')" aria-hidden="true" />
            <view class="title">我的房屋 · 共 {{ unitRows.length }} 套</view>
            <text class="link">房屋明细 →</text>
          </view>
          <view v-for="unit in unitPreview" :key="unit.unit_id" class="property-row">
            <text>{{ unit.specific_part || '房屋' }}</text>
            <text class="muted">{{ unit.description }}</text>
          </view>
        </view>
        <view v-if="reviewCount" class="home-review" @click="go(reviewUrl)">
          <view class="review-heading">待我确认的同住人申请 <text class="count">{{ reviewCount }}</text> ›</view>
          <view v-for="item in reviewItems" :key="item.id" class="property-row">
            <text>{{ item.applicant?.nickname || item.applicant_name || '同住人申请' }}</text>
            <text class="muted">{{ item.unit?.specific_part }}</text>
          </view>
        </view>
      </view>

      <view v-if="!meError && auth.isCommittee && tasks.length" class="card home-todo">
        <view class="card-head">
          <view class="title">待办审批 · {{ tasksCount }}</view>
          <text class="link" @click="go('/pages/approvals/index')">全部 →</text>
        </view>
        <view v-for="task in tasks" :key="task.instance_id" class="story" @click="go('/pages/approvals/index')">
          <view class="story-body">
            <view class="story-title">{{ task.title || task.subject_title || task.scopeLabel }}</view>
            <text class="muted">{{ task.scopeLabel }}　{{ formatDateTime(task.submitted_at) }}</text>
          </view>
          <text class="muted">›</text>
        </view>
      </view>
      <view v-if="!meError && auth.isRepresentative && pendingVotes.length" class="card home-votes">
        <view class="card-head">
          <view class="title">待我表决 · {{ pendingVotes.length }}</view>
          <text class="link" @click="go('/pages/polls/index')">全部 →</text>
        </view>
        <view v-for="item in pendingVotes" :key="item.id" class="story" @click="go('/pages/polls/detail?id=' + item.id)">
          <view class="story-body">
            <view class="story-title">{{ item.title }}</view>
            <text class="muted">截止 {{ formatDateTime(item.deadline) }}　{{ participationText(item.participation) }}</text>
          </view>
          <text class="muted">›</text>
        </view>
      </view>
      <view v-if="!meError && auth.isCommittee" class="card home-management">
        <view class="title">管理快捷</view>
        <view class="home-manage">
          <button class="home-manage-item" @click="go('/pages/finance/index')">
            <view class="home-manage-text">
              <text class="home-manage-title">收入表维护</text>
              <text class="home-manage-sub">查看与登记</text>
            </view>
            <text class="home-manage-arrow">→</text>
          </button>
          <button class="home-manage-item" @click="go('/pages/claims/index')">
            <view class="home-manage-text">
              <text class="home-manage-title">报销与备用金</text>
              <text class="home-manage-sub">申请与查看</text>
            </view>
            <text class="home-manage-arrow">→</text>
          </button>
          <button class="home-manage-item" @click="go('/pages/finance/index?kind=history')">
            <view class="home-manage-text">
              <text class="home-manage-title">历史支出导入</text>
              <text class="home-manage-sub">批量导入</text>
            </view>
            <text class="home-manage-arrow">→</text>
          </button>
          <button class="home-manage-item" @click="go('/pages/approvals/index')">
            <view class="home-manage-text">
              <text class="home-manage-title">待办<text v-if="tasksCount" class="count">{{ tasksCount }}</text></text>
              <text class="home-manage-sub">审批与表决任务</text>
            </view>
            <text class="home-manage-arrow">→</text>
          </button>
        </view>
      </view>

    </view>
  </ThemeRoot>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { POLLS_TITLE } from '../../../shared/portal-titles.mjs'
import ThemeRoot from '@/components/ThemeRoot.vue'
import HomeWeather from '@/components/HomeWeather.vue'
import BalanceTrend from '@/components/BalanceTrend.vue'
import { navigatePortal as go } from '@/utils/menu'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { getToken, mediaUrl, redirectToLogin } from '@/utils/http'
import { formatDateTime } from '@/utils/labels'

const auth = useAuthStore()
const theme = useThemeStore()
const ready = ref(false)
const now = ref(Date.now())
const meError = ref(false)
const showResolutions = ref(false)
const infoError = ref(false)
const infoPosts = ref([])
const resolutions = ref([])
const polls = ref([])
const accounts = ref([])
const accountsTotal = ref('0.00')
const formattedTotal = computed(() => {
  const [whole, fraction = ''] = String(accountsTotal.value).split('.')
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '.' + fraction.padEnd(2, '0')
})
const accountsError = ref(false)
const expanded = ref(false)
const trend = ref(null)
const tasks = ref([])
const tasksCount = ref(0)
const pendingVotes = ref([])
const reviewItems = ref([])
const pendingReview = ref(0)
const reviewUrl = '/pages/units/index?review=1'
const reviewCount = computed(() => auth.hasOwnerUnit && !meError.value ? pendingReview.value : 0)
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
  uni.downloadFile?.({
    url: mediaUrl(source), header: { Authorization: 'Bearer ' + token },
    success({ statusCode, tempFilePath }) {
      if (statusCode === 200 && getToken() === token && avatarSource === source) avatar.value = tempFilePath
    }
  })
}
const rows = data => Array.isArray(data) ? data : data?.results || []

function chooseTheme() {
  uni.showActionSheet({
    itemList: theme.list.map(item => item.name),
    async success({ tapIndex }) {
      const key = theme.list[tapIndex]?.key
      if (!key || key === theme.current) return
      try { await theme.select(key) }
      catch { uni.showToast({ title: '保存失败', icon: 'none' }) }
    }
  })
}

const publicFeed = computed(() => {
  const committeeItems = resolutions.value.map((r) => ({
    id: r.id,
    title: r.title,
    source: 'COMMITTEE',
    sortAt: r.decided_at || r.created_at || ''
  }))
  const repItems = (polls.value || [])
    .filter((p) => p.kind === 'REP_VOTE' && p.status === 'CLOSED')
    .map((p) => ({ id: p.id, title: p.title, source: 'REPRESENTATIVE', sortAt: p.deadline || p.created_at || '' }))
  return [...committeeItems, ...repItems]
    .sort((a, b) => String(b.sortAt).localeCompare(String(a.sortAt)))
    .slice(0, 5)
    .map(item => ({
      ...item, key: item.source + item.id,
      to: (item.source === 'REPRESENTATIVE' ? '/pages/polls/detail?id=' : '/pages/resolutions/detail?id=') + item.id
    }))
})

const identityText = computed(() => {
  if (meError.value) return '加载失败，请重试'
  if (auth.me) return auth.identitySummary.label // C-34 / ADR-080：单一最高身份，与 Web、管理端同口径
  return '加载中…'
})
const unitRows = computed(() => meError.value ? [] : auth.me?.identities?.units || [])
const unitPreview = computed(() => unitRows.value.slice(0, 3).map(unit => ({
  ...unit, description: [unit.role_label, unit.unit_type_label, unit.area_display].filter(Boolean).join(' · ')
})))
const openPolls = computed(() => polls.value.filter(item => item.status === 'OPEN'))
const poll = computed(() => openPolls.value[0])
const openPoll = () => go('/pages/polls/detail?id=' + poll.value.id)
const elapsed = computed(() => {
  const start = Date.parse(poll.value?.created_at)
  const end = Date.parse(poll.value?.deadline)
  if (!(end > start)) return null
  return Math.min(100, Math.max(0, Math.floor(100 * (now.value - start) / (end - start))))
})
const countdown = computed(() => {
  const ms = Date.parse(poll.value?.deadline) - now.value
  if (!(ms > 0)) return null
  const minutes = Math.floor(ms / 60000)
  const pad = n => String(n).padStart(2, '0')
  return { days: pad(Math.floor(minutes / 1440)), hours: pad(Math.floor(minutes / 60) % 24), minutes: pad(minutes % 60) }
})
const participationText = state => ({ VOTED: '已投票', NOT_VOTED: '未投票' }[state] || '状态待确认')

async function loadAccounts() {
  const token = getToken()
  try {
    const data = await api.accounts({ status: 'ENABLED', recent: 0, trend: 1 })
    if (getToken() !== token) return
    accounts.value = showAccountDetails.value ? data?.accounts || [] : []
    trend.value = showAccountDetails.value ? data?.trend : null
    accountsTotal.value = data?.total_balance ?? '0.00'
    accountsError.value = false
  } catch {
    if (getToken() !== token) return
    accounts.value = []
    trend.value = null
    accountsError.value = true
  }
}

async function reloadInfo() {
  const token = getToken()
  try {
    const data = await api.infoPosts({ page_size: 5 })
    if (getToken() !== token) return
    infoPosts.value = rows(data).slice(0, 5).map(item => {
      const cover = item.publication?.cover_thumbnail_url || item.publication?.cover_url
      return { ...item, cover: cover ? mediaUrl(cover) : '' }
    })
    infoError.value = false
  } catch {
    if (getToken() !== token) return
    infoPosts.value = []
    infoError.value = true
  }
}

// IFC-439：只对前 3 条 OPEN REP_VOTE 取详情判断参与状态，失败降级 UNKNOWN
async function loadRepVotes(list, token) {
  if (!auth.isRepresentative) return
  const candidates = list.filter((p) => p.status === 'OPEN' && p.kind === 'REP_VOTE').slice(0, 3)
  const settled = await Promise.allSettled(candidates.map((p) => api.poll(p.id)))
  if (getToken() !== token) return
  pendingVotes.value = settled
    .map((r, i) => {
      const p = candidates[i]
      if (r.status !== 'fulfilled') {
        return { id: p.id, deadline: p.deadline, title: p.title, participation: 'UNKNOWN' }
      }
      const detail = r.value || {}
      if (detail.can_respond === false) return null
      return { id: p.id, deadline: detail.deadline || p.deadline, title: detail.title || p.title, participation: detail.my_response ? 'VOTED' : 'NOT_VOTED' }
    })
    .filter(Boolean)
}

let loading
let activeToken
function load() {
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
    ready.value = false
    avatar.value = ''
    expanded.value = false
    accounts.value = []
    trend.value = null
    tasks.value = []
    reviewItems.value = []
    pendingVotes.value = []
    pendingReview.value = 0
    showResolutions.value = false
  }
  activeToken = token
  loading = loadHome(token).finally(() => { if (activeToken === token) loading = null })
  return loading
}

async function loadHome(token) {
  try {
    await auth.fetchMe()
    meError.value = false
  } catch { meError.value = true }
  if (getToken() !== token) return
  if (!meError.value) loadAvatar(token)
  ready.value = true
  const [resolutionResult, pollResult, housingResult, taskResult] = await Promise.allSettled([
    api.resolutions('public', { page_size: 5 }),
    api.polls(),
    !meError.value && auth.hasOwnerUnit ? api.housing() : null,
    !meError.value && auth.isCommittee ? api.tasks({ page: 1, page_size: 3 }) : null,
    loadAccounts(), reloadInfo()
  ])
  if (getToken() !== token) return
  resolutions.value = rows(resolutionResult.value).slice(0, 5)
  polls.value = rows(pollResult.value)
  const scopes = { RESOLUTION: '决议', EXPENSE: '报销/备用金', INCOME: '收入表' }
  tasks.value = rows(taskResult.value).slice(0, 3).map(task => ({
    ...task, scopeLabel: scopes[task.scope] || task.scope
  }))
  tasksCount.value = taskResult.value?.count ?? tasks.value.length
  pendingReview.value = Number(housingResult.value?.pending_review_count) || 0
  reviewItems.value = []
  if (reviewCount.value) {
    try {
      const data = await api.residentApplicationsToReview()
      if (getToken() !== token) return
      reviewItems.value = rows(data).slice(0, 3)
    } catch { /* 保留数量和确认入口 */ }
  }
  if (!meError.value) await loadRepVotes(polls.value, token)
}

onShow(load)
</script>
