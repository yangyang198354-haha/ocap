<template>
  <div class="page home">
    <PageHead title="主页" sr-only />
    <div class="dashboard">
      <CityBanner :name="auth.me?.profile?.nickname || (layoutReady ? '业主' : '')">
        <template v-if="layoutReady || meError">
          当前身份：{{ identityText }}
          <InviteButton label="邀请邻居" />
          <el-button v-if="meError" link size="small" @click="retryMe">重试</el-button>
          <router-link v-else-if="auth.isGuest" to="/units/pick" class="link home-action">去认证</router-link>
        </template>
        <span v-else class="sk-line hero-sk-meta" />
      </CityBanner>

      <template v-if="layoutReady || meError">
        <Inbox />
        <template v-for="m in bodyModules" :key="m.key">
        <section v-if="m.key === 'feed'" class="panel home-feed" aria-label="社区动态">
          <div class="panel-heading">
            <UiIcon name="doc" />
            <button type="button" :aria-pressed="!showResolutions" @click="showResolutions = false">信息公开</button>
            <button type="button" :aria-pressed="showResolutions" @click="showResolutions = true">公开决议 · {{ publicFeed.length }}</button>
            <router-link class="card-link" :to="showResolutions ? '/resolutions' : '/info'">查看全部 ›</router-link>
          </div>
          <div v-show="!showResolutions" class="home-info">
            <p v-if="infoError" role="status">公告加载失败，<button class="retry" @click="reloadInfo">重试</button></p>
            <p v-else-if="!infoPosts.length" class="empty-note">暂无公告</p>
            <router-link v-for="item in infoPosts" :key="item.id" class="story home-action" :to="'/info/' + item.id">
              <CoverImage v-if="item.publication?.cover_thumbnail_url || item.publication?.cover_url"
                          :src="item.publication.cover_thumbnail_url || item.publication.cover_url"
                          :crop="item.publication.cover_thumbnail_url ? undefined : item.publication.cover_crop" loading="lazy" />
              <div><strong>{{ item.title }}</strong>
                <small><span v-if="item.publication?.author">{{ item.publication.author }}</span>{{ formatDateTime(item.published_at) }}</small>
              </div>
              <span aria-hidden="true">›</span>
            </router-link>
          </div>
          <div v-show="showResolutions" class="home-latest">
            <p v-if="!publicFeed.length" class="empty-note">暂无公开决议</p>
            <router-link v-for="item in publicFeed" :key="item.source + item.id" :to="item.to" class="story home-action">
              <div><strong>{{ item.title }}</strong>
                <small><span>{{ item.source === 'REPRESENTATIVE' ? '业主代表决议' : '业委会决议' }}</span>{{ formatDateTime(item.sortAt) }}</small>
              </div>
              <span aria-hidden="true">›</span>
            </router-link>
          </div>
        </section>

        <div v-else-if="m.key === 'housing'" class="panel home-property">
          <section class="home-half home-housing" aria-label="我的房屋" :style="{ '--i': 0 }" @click="$router.push('/units')">
            <div class="card-head">
              <div class="card-head-main">
                <span class="card-icon"><UiIcon name="home" /></span>
                <h3 class="title title-flat">我的房屋 · 共 <AnimatedNumber :value="unitRows.length" /> 套</h3>
              </div>
              <router-link to="/units" class="link card-link" @click.stop>房屋明细<span class="card-link-arrow">→</span></router-link>
            </div>
            <ul class="home-summary">
              <li v-for="unit in unitRows.slice(0, 3)" :key="unit.unit_id" class="home-summary-row">
                <UiIcon name="home" />
                <b>{{ unit.specific_part || '房屋' }}</b>
                <span v-if="unit.role_label || unit.unit_type_label || unit.area_display" class="muted">
                  {{ [unit.role_label, unit.unit_type_label, unit.area_display].filter(Boolean).join(' · ') }}
                </span>
              </li>
            </ul>
          </section>
        </div>

        <section v-else-if="m.key === 'finance'" class="panel home-half home-accounts" aria-label="财务公开" :style="{ '--i': 0 }" @click="$router.push('/reports')">
          <div class="card-head">
            <div class="card-head-main">
              <span class="card-icon"><UiIcon name="wallet" /></span>
              <h3 class="title title-flat">财务公开</h3>
            </div>
            <router-link to="/reports" class="link card-link" @click.stop>财务报表<span class="card-link-arrow">→</span></router-link>
          </div>
          <HomeFinance :key="showAccountDetails" :details="showAccountDetails" />
        </section>

        <section v-else-if="m.key === 'polls'" class="panel home-full home-poll" :aria-label="PORTAL_TITLES.polls" :style="{ '--i': 0 }">
          <div class="card-head">
            <div class="card-head-main">
              <span class="card-icon"><UiIcon name="vote" /></span>
              <h3 class="title title-flat">{{ PORTAL_TITLES.polls }} · <AnimatedNumber :value="openPolls ? openPolls.length : 0" /></h3>
            </div>
            <router-link to="/polls" class="link card-link">查看全部<span class="card-link-arrow">→</span></router-link>
          </div>
          <template v-if="poll">
            <router-link :to="`/polls/${poll.id}`" class="home-poll-title home-action">{{ poll.title }}</router-link>
            <div class="meta">
              <span>{{ poll.kind === 'REP_VOTE' ? '业主代表投票' : '调查' }}</span>
              <span v-if="poll.deadline">截止 {{ formatDateTime(poll.deadline) }}</span>
            </div>
            <div v-if="elapsed !== null" class="poll-progress">
              时间进度 {{ elapsed }}%
              <progress max="100" :value="elapsed" aria-label="时间进度" />
            </div>
            <div v-if="countdown" class="home-countdown" aria-label="距截止">
              <div><b class="mono">{{ pad(countdown.days) }}</b><span>天</span></div>
              <div><b class="mono">{{ pad(countdown.hours) }}</b><span>时</span></div>
              <div><b class="mono">{{ pad(countdown.minutes) }}</b><span>分</span></div>
            </div>
            <el-button type="primary" class="home-poll-btn" @click="$router.push(`/polls/${poll.id}`)">{{ elapsed === 100 ? '查看详情' : '立即参与' }} ↗</el-button>
          </template>
          <div v-else class="home-empty">
            <UiIcon name="clipboard" class="home-empty-icon is-neon" />
            <UiIcon name="ballot" class="home-empty-icon is-terminal" />
            <p class="empty-note">暂无进行中的投票</p>
            <router-link to="/polls" class="link card-link">查看历史<span class="card-link-arrow">→</span></router-link>
          </div>
        </section>

        </template>
      </template>
      <template v-else>
        <section v-for="n in 5" :key="`sk-${n}`" class="panel home-skeleton" :class="n === 5 ? 'home-full' : 'home-half'" :style="{ '--i': 0 }" aria-hidden="true">
          <div class="sk-line sk-title" />
          <div class="sk-line" />
          <div class="sk-line sk-short" />
        </section>
      </template>
    </div>
  </div>
</template>

<script setup>
import InviteButton from '@/portal/InviteButton.vue'
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_TITLES } from '@/layout/menus'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { infoApi, pollApi, resolutionApi } from '@/shared/api'
import { remaining } from '@/shared/voteShare'
import { formatDateTime } from '@/shared/format'
import Inbox from './Inbox.vue'
import { useInboxStore } from '@/stores/inbox'
import { readIdentityCache } from '@/shared/identityCache'
import { useAuthStore } from '@/stores/auth'
import AnimatedNumber from './AnimatedNumber.vue'
import CityBanner from '@/layout/CityBanner.vue'
import CoverImage from '@/shared/CoverImage.vue'
import HomeFinance from './HomeFinance.vue'
import UiIcon from './UiIcon.vue'

const auth = useAuthStore()
// 缓存只用于身份首帧，待办以当前用户的实时查询为准。
const identityCache = auth.token ? readIdentityCache() : null
const resolutions = ref([])
const inbox = useInboxStore()
const polls = ref(null)
const infoPosts = ref([])
const meError = ref(false)
const showAccountDetails = computed(() => Boolean(auth.me?.identities) && !auth.isGuest)
const infoError = ref(false)
const showResolutions = ref(false)
async function reloadInfo() {
  try {
    const data = await infoApi.list({ page_size: 5 })
    infoPosts.value = data.results || data
    infoError.value = false
  } catch { infoError.value = true }
}

const bodyModules = computed(() => {
  const keys = ['feed', 'finance', 'polls']
  if (unitRows.value.length) keys.push('housing')
  return keys.map(key => ({ key }))
})

const publicFeed = computed(() => {
  const committeeItems = resolutions.value.map((r) => ({
    id: r.id,
    title: r.title,
    source: 'COMMITTEE',
    to: `/resolutions/${r.id}`,
    sortAt: r.decided_at || r.created_at || ''
  }))
  const repItems = (polls.value || [])
    .filter((p) => p.kind === 'REP_VOTE' && p.status === 'CLOSED')
    .map((p) => ({
      id: p.id,
      title: p.title,
      source: 'REPRESENTATIVE',
      to: `/polls/${p.id}`,
      sortAt: p.deadline || p.created_at || ''
    }))
  return [...committeeItems, ...repItems]
    .sort((a, b) => String(b.sortAt).localeCompare(String(a.sortAt)))
    .slice(0, 5)
})

// C-34 / ADR-080：单一最高身份取 identitySummary（与"我的"、管理端目录同口径）；加载中/失败不显示"游客"
const identityText = computed(() => {
  if (auth.me) return auth.identitySummary.label
  return meError.value ? '加载失败，请重试' : '加载中…'
})
const unitRows = computed(() => auth.me?.identities?.units || [])
const layoutReady = ref(Boolean(identityCache?.me?.identities))

const pad = (n) => String(n).padStart(2, '0')

const openPolls = computed(() => (polls.value ? polls.value.filter((p) => p.status === 'OPEN') : null))
const poll = computed(() => openPolls.value?.[0] || null)
const now = ref(Date.now())
let timer, guard
onUnmounted(() => {
  clearInterval(timer)
  clearTimeout(guard)
})
const elapsed = computed(() => {
  const start = Date.parse(poll.value?.created_at)
  const end = Date.parse(poll.value?.deadline)
  if (!(end > start)) return null
  return Math.max(0, Math.min(100, Math.floor(100 * (now.value - start) / (end - start))))
})
const countdown = computed(() => {
  const r = remaining(poll.value?.deadline, now.value)
  return r && !r.expired ? r : null
})

async function retryMe() {
  meError.value = false
  try {
    await auth.fetchMe()
    inbox.refresh(true)
  } catch (e) {
    meError.value = true
  }
}

onMounted(async () => {
  // 兜底：各请求均有独立 catch，正常不会走到这里；仅在极端挂起时 8s 后强制放行
  timer = setInterval(() => { now.value = Date.now() }, 30000)
  guard = setTimeout(() => { layoutReady.value = true }, 8000)
  try {
    if (identityCache?.me?.identities) {
      // 已有缓存身份：先按缓存渲染，再后台校准，不阻塞首屏
      auth.fetchMe().then(() => inbox.refresh()).catch(() => {})
    } else {
      try {
        await auth.fetchMe()
        meError.value = false
      } catch (e) {
        meError.value = true
      }
    }
    const [resolutionResult, pollResult] = await Promise.allSettled([
      resolutionApi.list('public', { page_size: 5 }),
      pollApi.list(),
      reloadInfo(), inbox.refresh()
    ])
    resolutions.value = resolutionResult.status === 'fulfilled'
      ? (resolutionResult.value.results || resolutionResult.value || [])
      : []
    polls.value = pollResult.status === 'fulfilled'
      ? (pollResult.value.results || pollResult.value || [])
      : null
  } finally {
    clearTimeout(guard)
    layoutReady.value = true
  }
})
</script>

<style scoped>
.home-action, .home .card-link {
  transition: background var(--motion-base, 220ms) var(--motion-ease, ease);
}
.home-action { color: var(--text); border-radius: var(--radius-md); }
.home-action:is(:hover, :focus-visible), .home .card-link:is(:hover, :focus-visible) {
  background: var(--surface-tint, var(--glass));
}
.home-action:focus-visible, .home .card-link:focus-visible {
  outline: 2px solid var(--accent-text);
  outline-offset: 2px;
}
.home-poll-title { padding: 4px 6px; }
.home-meta .home-action { color: var(--accent-text); padding: 2px 4px; }
.home-housing, .home-accounts { cursor: pointer; }
.home :is(.home-housing, .home-accounts):hover:not(:has(a:hover, button:hover)) {
  background: var(--surface-tint, var(--glass));
}
.home-summary { display: grid; list-style: none; margin: 0; padding: 0; }
.home-summary-row {
  display: flex; flex-wrap: wrap; gap: 3px 10px; align-items: baseline;
  padding: 9px 4px; border-top: 1px solid var(--line); overflow-wrap: anywhere;
}
.home-summary-row .muted { font-size: 13px; }
.home-empty { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 4px 0 8px; }
.home-empty .home-empty-icon { display: none; }
.card-icon.is-warning { color: var(--warning); }
/* 身份/结构加载骨架：Hero 与网格同一时刻用骨架占位，数据齐了再一起显示 */
.sk-line { height: 12px; border-radius: 8px; background: var(--glass); animation: sk-pulse 1.4s ease-in-out infinite; }
.hero-sk-title { width: 55%; height: 24px; margin: 6px 0; }
.hero-sk-meta { width: 40%; }
.home-skeleton { min-height: 128px; display: flex; flex-direction: column; justify-content: center; gap: 14px; }
.home-skeleton .sk-line.sk-title { width: 42%; height: 16px; }
.home-skeleton .sk-line.sk-short { width: 64%; }
@keyframes sk-pulse { 50% { opacity: .45; } }
html[data-perf="low"] .sk-line { animation: none; }
@media (prefers-reduced-motion: reduce) {
  .sk-line { animation: none; }
}
/* 卡内文本/数字入场：整卡不再整体淡入，改由内容块 45~120ms 错峰上浮，避免两层淡入叠加 */
.dashboard > .panel { animation: none; }
@media (prefers-reduced-motion: no-preference) {
  .dashboard > .panel:not(.home-skeleton) > * {
    animation: content-rise 260ms var(--motion-ease, cubic-bezier(.2, .7, .2, 1)) both;
  }
  .dashboard > .panel:not(.home-skeleton) > *:nth-child(2) { animation-delay: 45ms; }
  .dashboard > .panel:not(.home-skeleton) > *:nth-child(3) { animation-delay: 90ms; }
  .dashboard > .panel:not(.home-skeleton) > *:nth-child(4) { animation-delay: 120ms; }
}
@keyframes content-rise {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: none; }
}
html[data-perf="low"] .dashboard > .panel:not(.home-skeleton) > * { animation: none !important; }
</style>
