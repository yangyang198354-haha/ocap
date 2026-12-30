<template>
  <div class="shell portal-shell" :class="{ 'is-resizing': resizing, 'is-cyber': route.path === '/cyber' }" :style="{ '--side-w': collapsed ? '0px' : `${sidebarWidth}px` }">
    <div v-show="!collapsed" class="portal-sidebar-frame">
    <aside class="side">
      <router-link to="/" class="side-brand portal-side-brand">
        <BrandWordmark class="side-brand-name brand-wordmark" />
      </router-link>
      <div class="side-section">社区服务</div>
      <nav v-if="isWide" class="primary-pages" aria-label="主要页面">
        <span v-if="primaryIndex >= 0" class="primary-slide" :style="{ transform: 'translateY(' + primaryIndex * 52 + 'px)' }" />
        <router-link v-for="(item,index) in primary" :key="item.to" class="side-item" :to="item.to"
                     :aria-current="index === primaryIndex ? 'page' : undefined">
          <UiIcon class="side-icon" :name="item.icon" />{{ item.label }}
        </router-link>
      </nav>
      <div v-if="isWide" class="side-section">常用功能</div>
      <router-link v-if="auth.isCommittee" class="side-item" active-class="is-active" to="/workbench">
        <UiIcon class="side-icon" name="task" />我的工作台
      </router-link>
      <SideNav :menu="communityMenu" :badges="{ pendingReview: housing.pendingReviewCount }" />
      <div class="side-section">个人中心</div>
      <nav class="personal-links" aria-label="个人中心">
        <router-link v-for="link in shortcuts" :key="link.key" :to="link.key === 'me.applications' ? '/units/applications?tab=linked' : link.to" class="side-item" active-class="is-active">
          <UiIcon class="side-icon" :name="link.icon" />{{ link.label }}
          <span v-if="link.badge && housing.pendingReviewCount" class="side-badge">{{ housing.pendingReviewCount }}</span>
        </router-link>
      </nav>
      <CyberLink />
    </aside>
      <div class="sidebar-resizer" role="separator" aria-label="调整导航栏宽度" aria-orientation="vertical"
           tabindex="0" :aria-valuemin="180" :aria-valuemax="maxSidebarWidth()" :aria-valuenow="sidebarWidth"
           @pointerdown="startResize" @keydown="resizeWithKeyboard" />
    </div>
    <div class="shell-main">
      <header v-if="desktop || !['/info','/me'].includes(route.path)" class="topbar" :class="{ 'home-toolbar': phoneHome }">
        <div v-if="secondary" class="phone-header">
          <button type="button" aria-label="返回" @click="back">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 4l-8 8 8 8"/></svg>
          </button>
          <strong>{{ mobileFinance && route.query.report_id ? '报表详情' : phoneTitle }}</strong>
          <button v-if="!mobileAccount && !mobileWork && !mobileParticipation && !mobileUnits && !mobileFinance && !route.path.startsWith('/info/')" type="button" aria-label="打开主导航" @click="drawerOpen = true"><UiIcon name="menu" /></button>
        </div>
        <div v-else class="topbar-inner row">
          <button v-if="!phoneHome" type="button" class="portal-nav-toggle" :aria-label="collapsed ? '展开导航' : '收起导航'"
                  :title="collapsed ? '展开导航' : '收起导航'" :aria-expanded="!collapsed" @click="toggleSidebar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <rect x="3" y="3" width="18" height="18" rx="2" /><path d="M9 3v18" />
              <path :d="collapsed ? 'm13 9 3 3-3 3' : 'm16 9-3 3 3 3'" />
            </svg>
          </button>
          <button v-if="!phoneHome" type="button" class="portal-menu-btn" aria-label="打开主导航"
                  aria-controls="portal-nav-drawer" :aria-expanded="drawerOpen" @click="drawerOpen = true">
            <UiIcon name="menu" />
          </button>
          <router-link to="/" class="brand brand-wordmark brand-lockup">
            <BrandMark v-if="!phoneHome" :size="40" />
            <BrandWordmark />
          </router-link>
          <strong class="shell-caption">{{ workTitle || primary[primaryIndex]?.label || active.leaf?.label || active.node?.label || '个人中心' }}</strong>
          <Inbox bell />
          <div class="topbar-user"><PortalUserMenu /></div>
        </div>
      </header>
      <main ref="main" class="portal-main layout-main" :class="{ 'business-page': route.path !== '/', 'phone-secondary': secondary }">
        <SubNavBar v-if="!mobileAccount && !mobileWork && !mobileParticipation && !mobileUnits && !mobileFinance && active.node && active.node.children" :items="active.node.children" :badges="{ pendingReview: housing.pendingReviewCount }" />
        <router-view v-slot="{ Component }">
          <KeepAlive include="InfoList">
            <component :is="Component" :key="route.path.startsWith('/polls/') || route.path.startsWith('/info/') ? route.path : undefined" />
          </KeepAlive>
        </router-view>
      </main>
    </div>
    <BottomTabBar v-if="!secondary" />
    <el-drawer v-model="drawerOpen" direction="ltr" size="min(300px, 84vw)" append-to-body
               class="portal-nav-drawer" title="主导航">
      <SideNav id="portal-nav-drawer" id-prefix="portal-drawer-sub" :menu="menu"
               :badges="{ pendingReview: housing.pendingReviewCount }" />
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, provide, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'
import BrandMark from '@/brand/BrandMark.vue'
import BrandWordmark from '@/brand/BrandWordmark.vue'
import SideNav from '@/layout/SideNav.vue'
import SubNavBar from '@/layout/SubNavBar.vue'
import CyberLink from '@/layout/CyberLink.vue'
import { PORTAL_MENU, PORTAL_TITLES, PORTAL_USER_MENU, resolveActive, visibleMenu } from '@/layout/menus'
import { useIsWide } from '@/layout/useBreakpoint'
import { useThemeStore } from '@/theme/store'
import PortalUserMenu from './PortalUserMenu.vue'
import BottomTabBar from './BottomTabBar.vue'
import UiIcon from './UiIcon.vue'
import Inbox from './Inbox.vue'
import { useInboxStore } from '@/stores/inbox'

const inbox = useInboxStore()
provide('refreshInbox', () => inbox.refresh(true))
const route = useRoute()
const router = useRouter()
const desktop = useIsWide()
const mobileAccount = computed(() => !desktop.value && (
  (route.path.startsWith('/me/') && route.path !== '/me/identity') || route.path.startsWith('/users/')
))
provide('mobileAccount', mobileAccount)
const accountTitle = computed(() => {
  if (!mobileAccount.value || !['/me/settings','/me/style'].includes(route.path)) return ''
  return route.query.tab === 'security' ? '账号安全' : route.query.tab === 'signature' ? '手写签名' : '主题外观'
})
const mobileWork = computed(() => !desktop.value && ['/workbench','/tasks','/claims','/income','/historical-expenses'].includes(route.path))
provide('mobileWork', computed(() => !desktop.value))
const mobileParticipation = computed(() => !desktop.value && /^\/(resolutions|polls)(\/|$)/.test(route.path))
provide('mobileParticipation', computed(() => !desktop.value))
const pollKind = ref('')
provide('pollKind', pollKind)
const mobileFinance = computed(() => !desktop.value && route.path === '/reports')
const mobileUnits = computed(() => !desktop.value && (route.path.startsWith('/units') || route.path === '/me/identity'))
const unitTitle = computed(() => {
  if (!mobileUnits.value) return ''
  const { guide, tab, unit } = route.query
  if (tab === 'review' || route.hash === '#review') return '待处理申请'
  if (tab === 'records' || tab === 'mine') return '认证记录'
  if (route.path === '/units/appeal') return '提交证明材料'
  if (route.path === '/units/pick') return ({ owner:'业主认证', resident:'同住申请' })[guide] || '身份认证'
  if (route.path === '/units/applications') return tab === 'form' ? '同住申请' : '同住管理'
  return unit ? '房屋详情' : '我的房屋'
})
const phoneHome = computed(() => !desktop.value && route.path === '/')
const secondary = computed(() => !desktop.value && !['/', '/info', '/cyber', '/me'].includes(route.path))
const phoneTitles = {
  '/me/profile':'个人资料', '/me/phone':'绑定手机', '/me/email':'邮箱验证', '/me/password':'设置密码',
  '/me/cancel':'账号注销', '/me/privacy':'隐私保护', '/me/style':'主题外观', '/me/settings':'系统设置',
  '/units':'我的房屋', '/me/identity':'我的房屋', '/units/pick':'身份认证', '/units/appeal':'产权核验',
  '/units/applications':'同住管理', '/reports':'财务公开', '/income':'收入管理', '/claims':'报销与备用金',
  '/polls':'意见收集', '/resolutions':'公开决议', '/resolutions/todo':'待我处理', '/resolutions/mine':'我发起的'
}
const detailParents = { info:'/info', polls:'/polls', resolutions:'/resolutions', users:'/me', units:'/me', me:'/me' }
const phoneTitle = computed(() => (mobileParticipation.value && route.path.startsWith('/polls') && (pollKind.value || route.query.kind)==='REP_VOTE' ? '业主代表表决' : '') || accountTitle.value || unitTitle.value || workTitle.value || phoneTitles[route.path] ||
  ({ info:'信息公开详情', polls:'意见收集详情', resolutions:'决议详情', users:'个人主页' })[route.path.split('/')[1]] || '社区服务')
function back() {
  const previous = window.history.state?.back
  if (mobileFinance.value && route.query.report_id && !previous?.startsWith('/reports')) {
    return router.replace({ query:{ ...route.query, report_id:undefined, view:'reports' } })
  }
  if (previous && !/^\/(admin|login|register|forgot-password)(\/|\?|$)/.test(previous)) return router.back()
  if (mobileUnits.value && (route.path !== '/units' || route.query.unit || route.query.tab || route.hash)) return router.replace('/units')
  if (route.path.startsWith('/polls/') && (pollKind.value || route.query.kind)==='REP_VOTE') return router.replace('/polls?kind=REP_VOTE')
  if (mobileWork.value && (route.query.id || route.query.action)) return router.replace({path:route.path,query:{view:route.query.view,kind:route.query.kind}})
  if (mobileAccount.value) {
    return router.replace(['/me/phone','/me/password','/me/email','/me/cancel'].includes(route.path) ? '/me/settings?tab=security' : '/me')
  }
  const parent = detailParents[route.path.split('/')[1]]
  router.replace(parent && parent !== route.path ? parent : '/')
}
const auth = useAuthStore()
provide('infoEngagement', ref(null))
provide('portalProfileId', computed(() => auth.me?.profile?.id))
const housing = useHousingStore()
const themeStore = useThemeStore()
const drawerOpen = ref(false)
const isWide = useIsWide('(min-width: 881px)')
const primary = [
  { to: '/', label: '我的首页', icon: 'home' },
  { to: '/info', label: '信息公开', icon: 'doc' },
  { to: '/cyber', label: PORTAL_TITLES.cyber, icon: 'orbit' },
  { to: '/me/profile', label: '个人中心', icon: 'user' }
]
const primaryIndex = computed(() => primary.findIndex(item => item.to === route.path ||
  (item.to === '/info' && route.path.startsWith('/info/'))))
const main = ref()
watch(() => route.path, path => {
  stopResize()
  // 公告列表自行恢复阅读位置。其他手机页面进入时避免沿用上一页的滚动偏移。
  if (!desktop.value && path !== '/info') {
    const top = window.history.state?.scroll?.top || 0
    if (window.scrollY !== top) window.scrollTo(0, top)
  }
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return
  const top = primary.some(item => item.to === path)
  main.value?.animate?.([{ opacity: .4, transform: top ? 'translateY(8px)' : 'translateX(24px)' },
    { opacity: 1, transform: 'none' }], { duration: top ? 180 : 260, easing: 'ease-out' })
}, { flush: 'post' })
const STORAGE_KEY = 'ocap_portal_sidebar'
let saved = {}
try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') || {} } catch { /* 使用默认布局 */ }
function maxSidebarWidth() { return Math.max(180, Math.min(400, Math.floor(window.innerWidth * .35))) }
function clampWidth(width) { return Math.round(Math.max(180, Math.min(maxSidebarWidth(), width))) }
const sidebarWidth = ref(clampWidth(Number.isFinite(saved.width) ? saved.width : Math.max(248, Math.min(300, window.innerWidth * .17))))
const collapsed = ref(saved.collapsed === true)
const resizing = ref(false)
let dragStart = 0
let initialWidth = 0
let pointerId = null
function persistSidebar() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ width: sidebarWidth.value, collapsed: collapsed.value })) } catch { /* 存储不可用时仍可操作 */ }
}
function stopResize() {
  if (resizing.value) persistSidebar()
  resizing.value = false
  pointerId = null
  window.removeEventListener('pointermove', moveResize)
  window.removeEventListener('pointerup', stopResize)
  window.removeEventListener('pointercancel', stopResize)
  window.removeEventListener('blur', stopResize)
}
function moveResize(event) {
  if (event.pointerId !== pointerId) return
  sidebarWidth.value = clampWidth(initialWidth + event.clientX - dragStart)
}
function startResize(event) {
  if (event.button !== 0 || !isWide.value) return
  event.preventDefault()
  dragStart = event.clientX
  initialWidth = sidebarWidth.value
  pointerId = event.pointerId
  resizing.value = true
  window.addEventListener('pointermove', moveResize)
  window.addEventListener('pointerup', stopResize)
  window.addEventListener('pointercancel', stopResize)
  window.addEventListener('blur', stopResize)
}
function resizeWithKeyboard(event) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  sidebarWidth.value = clampWidth(event.key === 'Home' ? 180 : event.key === 'End' ? maxSidebarWidth() : sidebarWidth.value + (event.key === 'ArrowLeft' ? -16 : 16))
  persistSidebar()
}
function toggleSidebar() {
  stopResize()
  collapsed.value = !collapsed.value
  persistSidebar()
}
function onWindowResize() { sidebarWidth.value = clampWidth(sidebarWidth.value) }
window.addEventListener('resize', onWindowResize)
onBeforeUnmount(() => { stopResize(); window.removeEventListener('resize', onWindowResize) })
// 菜单按身份显示，需要先取 /me；未加载时先显示全员项（AC-211-04）
const workTitle = computed(() => ({
  '/workbench':'我的工作台', '/tasks':route.query.id?'审批详情':'审批中心', '/historical-expenses':'历史支出导入',
  '/income':route.query.action==='create'?'新增收入':'收入管理',
  '/claims':({ create:route.query.type==='ADVANCE'?'预借备用金':'报销申请', settle:'备用金核销' })[route.query?.action]
})[route.path])
const menu = computed(() => visibleMenu(PORTAL_MENU, { isCommittee: auth.isCommittee }))
const communityMenu = computed(() => menu.value.filter(node => node.key !== 'cyber' && (!isWide.value || !['home', 'info'].includes(node.key))))
const shortcutIcons = { 'me.units': 'home', 'me.applications': 'user', 'me.settings': 'settings' }
const shortcuts = PORTAL_USER_MENU.filter(link => shortcutIcons[link.key]).map(link => ({ ...link, icon: shortcutIcons[link.key] }))
const active = computed(() => resolveActive(PORTAL_MENU, route.path))

function refreshVisible() {
  if (!document.hidden) inbox.refresh()
}
let clock
onMounted(async () => {
  document.addEventListener('visibilitychange', refreshVisible)
  clock = setInterval(() => { inbox.now = Date.now() }, 30000)
  if (!auth.me?.identities) await auth.fetchMe().catch(() => null)
  inbox.refresh()
})
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', refreshVisible)
  clearInterval(clock)
})
watch(() => route.path, path => {
  if (path === '/' || path === '/units' || path.startsWith('/units/')) inbox.refresh(true)
})

watch(isWide, () => stopResize())
watch([() => route.fullPath, () => themeStore.current, isWide], () => { drawerOpen.value = false })
</script>

<style scoped>
.phone-header { display:grid; grid-template-columns:44px minmax(0,1fr) 44px; align-items:center; padding:4px 10px; text-align:center; font-size:17px }
.phone-header button { display:grid; place-items:center; height:44px; border:0; background:none; color:var(--text); font-size:20px; cursor:pointer }
.portal-shell .phone-secondary { --tabbar-h:0px; padding-bottom:env(safe-area-inset-bottom) }
.phone-secondary :deep(.personal-nav) { display:none }
.phone-secondary :deep(.page-head:not(:has(.page-desc,.page-actions > *))) {
  position:absolute; width:1px; height:1px; clip-path:inset(50%); overflow:hidden; margin:0; padding:0;
}
@media(max-width:767.98px) {
  html[data-theme] .portal-shell .topbar-inner .topbar-user { display:none }
  html[data-theme] .portal-shell .topbar-inner { min-height:52px; padding:4px 12px }
  html[data-theme] .portal-shell .home-toolbar { position:static; background:transparent; backdrop-filter:none; border:0; box-shadow:none }
  html[data-theme] .portal-shell .home-toolbar .topbar-inner { min-height:44px; padding:0 12px; justify-content:space-between }
  .home-toolbar .brand :deep(.maple-name) { width:109px; height:25px }
}
.portal-shell > .shell-main { grid-column: 2; }
/* 赛博宇宙使用独立导航，窄屏保留公共底栏。 */
.portal-shell.is-cyber { display:block; height: 100dvh; min-height: 0; overflow: hidden; }
.is-cyber > .shell-main { display: flex; flex-direction: column; height: 100%; min-height: 0; }
.portal-shell.is-cyber .topbar, .portal-shell.is-cyber .portal-sidebar-frame { display:none; }
html[data-theme] .portal-shell.is-cyber .portal-main { padding:0; width:100%; max-width:none; margin:0; container: cyber-panel / inline-size; display: flex; flex: 1; flex-direction: column; min-height: 0; overflow: hidden; }
@media (max-width: 767.98px) {
  .portal-shell.is-cyber { box-sizing: border-box; padding-bottom: calc(var(--tabbar-h) + env(safe-area-inset-bottom)); }
  .is-cyber .portal-main { padding-bottom: 0; }
}
.portal-sidebar-frame { position: sticky; top: 0; height: 100dvh; min-width: 0; }
.portal-sidebar-frame .side { width: 100%; box-sizing: border-box; }
.sidebar-resizer { position: absolute; inset: 0 -4px 0 auto; width: 8px; z-index: 20; cursor: col-resize; touch-action: none; }
.sidebar-resizer:hover, .sidebar-resizer:focus-visible, .is-resizing .sidebar-resizer { background: color-mix(in srgb, var(--accent) 40%, transparent); }
.portal-nav-toggle { display: inline-grid; place-items: center; flex: none; width: var(--hit-min); height: var(--hit-min); margin-right: auto; cursor: pointer; color: var(--text); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-btn); }
.portal-shell.is-resizing { cursor: col-resize; user-select: none; }
@media (max-width: 880px) { .portal-sidebar-frame, .portal-nav-toggle { display: none; } }

.portal-menu-btn {
  display: none;
  place-items: center;
  flex: none;
  width: var(--hit-min);
  height: var(--hit-min);
  padding: 0;
  border: 1px solid var(--line);
  border-radius: var(--radius-btn);
  background: var(--surface);
  color: var(--accent-text);
  cursor: pointer;
}
.primary-pages { display:grid; position:relative; gap:4px; padding:0 14px; margin-top:10px }
.primary-pages .side-item { height:48px; position:relative; box-sizing:border-box }
.primary-slide { position:absolute; inset:0 14px auto; height:48px; background:var(--portal-action); border-radius:var(--radius-md); pointer-events:none }
.portal-shell .side .primary-pages .side-item[aria-current=page] { color:var(--portal-action-text); background:transparent }
@media(prefers-reduced-motion:no-preference) {
  .primary-slide { transition:transform .24s ease }
  .portal-shell:not(.is-resizing) { transition:grid-template-columns .24s ease }
}
</style>
