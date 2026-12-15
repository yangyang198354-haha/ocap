<template>
  <div class="shell portal-shell" :class="{ 'is-resizing': resizing, 'is-cyber': route.path === '/cyber' }" :style="{ '--side-w': collapsed ? '0px' : `${sidebarWidth}px` }">
    <div v-show="!collapsed" class="portal-sidebar-frame">
    <aside class="side">
      <router-link to="/" class="side-brand portal-side-brand">
        <BrandMark :size="40" />
        <BrandWordmark class="side-brand-name brand-wordmark" />
      </router-link>
      <div class="side-section">社区服务</div>
      <SideNav :menu="communityMenu" :badges="{ pendingReview: housing.pendingReviewCount }" />
      <div class="side-section">个人中心</div>
      <nav class="personal-links" aria-label="个人中心">
        <router-link v-for="link in shortcuts" :key="link.key" :to="link.to" class="side-item" active-class="is-active">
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
      <header class="topbar">
        <div class="topbar-inner row">
          <button type="button" class="portal-nav-toggle" :aria-label="collapsed ? '展开导航' : '收起导航'"
                  :title="collapsed ? '展开导航' : '收起导航'" :aria-expanded="!collapsed" @click="toggleSidebar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <rect x="3" y="3" width="18" height="18" rx="2" /><path d="M9 3v18" />
              <path :d="collapsed ? 'm13 9 3 3-3 3' : 'm16 9-3 3 3 3'" />
            </svg>
          </button>
          <button type="button" class="portal-menu-btn" aria-label="打开主导航"
                  aria-controls="portal-nav-drawer" :aria-expanded="drawerOpen" @click="drawerOpen = true">
            <UiIcon name="menu" />
          </button>
          <router-link to="/" class="brand brand-wordmark brand-lockup">
            <BrandMark :size="40" />
            <BrandWordmark />
          </router-link>
          <strong class="shell-caption">{{ active.leaf?.label || active.node?.label || '个人中心' }}</strong>
          <ThemeSwitch />
          <router-link v-if="housing.pendingReviewCount" class="pending-alert" to="/units?tab=review"
                       :aria-label="'待我确认的同住人申请 ' + housing.pendingReviewCount + ' 条'"><UiIcon name="bell" /></router-link>
          <div class="topbar-user"><PortalUserMenu /></div>
        </div>
      </header>
      <main class="portal-main layout-main" :class="{ 'business-page': route.path !== '/' }">
        <SubNavBar v-if="active.node && active.node.children" :items="active.node.children" :badges="{ pendingReview: housing.pendingReviewCount }" />
        <router-view v-slot="{ Component }">
          <KeepAlive include="InfoList">
            <component :is="Component" />
          </KeepAlive>
        </router-view>
      </main>
    </div>
    <BottomTabBar />
    <el-drawer v-model="drawerOpen" direction="ltr" size="min(300px, 84vw)" append-to-body
               class="portal-nav-drawer" title="主导航">
      <SideNav id="portal-nav-drawer" id-prefix="portal-drawer-sub" :menu="menu"
               :badges="{ pendingReview: housing.pendingReviewCount }" />
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'
import BrandMark from '@/brand/BrandMark.vue'
import BrandWordmark from '@/brand/BrandWordmark.vue'
import SideNav from '@/layout/SideNav.vue'
import SubNavBar from '@/layout/SubNavBar.vue'
import ThemeSwitch from '@/layout/ThemeSwitch.vue'
import CyberLink from '@/layout/CyberLink.vue'
import { PORTAL_MENU, PORTAL_USER_MENU, resolveActive, visibleMenu } from '@/layout/menus'
import { useIsWide } from '@/layout/useBreakpoint'
import { useThemeStore } from '@/theme/store'
import PortalUserMenu from './PortalUserMenu.vue'
import BottomTabBar from './BottomTabBar.vue'
import UiIcon from './UiIcon.vue'

const route = useRoute()
const auth = useAuthStore()
const housing = useHousingStore()
const themeStore = useThemeStore()
const drawerOpen = ref(false)
const isWide = useIsWide('(min-width: 881px)')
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
const menu = computed(() => visibleMenu(PORTAL_MENU, { isCommittee: auth.isCommittee }))
const communityMenu = computed(() => menu.value.filter(node => node.key !== 'cyber'))
const shortcutIcons = { 'me.units': 'home', 'me.applications': 'user', 'me.settings': 'settings' }
const shortcuts = PORTAL_USER_MENU.filter(link => shortcutIcons[link.key]).map(link => ({ ...link, icon: shortcutIcons[link.key] }))
const active = computed(() => resolveActive(PORTAL_MENU, route.path))

onMounted(async () => {
  // DEF-002：登录后 auth.me 只是登录响应的简要对象（无 identities），也要补取 /me，否则角标按"无房屋"刷成 0
  if (!auth.me || !auth.me.identities) await auth.fetchMe().catch(() => null)
  housing.refreshPendingBadge()
})

// 进入"我的房屋"各页时再静默刷新一次角标
watch(() => route.path, (path) => {
  if (path === '/units' || path.startsWith('/units/')) housing.refreshPendingBadge()
})

watch(isWide, () => stopResize())
watch([() => route.fullPath, () => themeStore.current, isWide], () => { drawerOpen.value = false })
</script>

<style scoped>
.portal-shell > .shell-main { grid-column: 2; }
/* Chat owns the remaining viewport; the header keeps its actual theme-dependent height. */
.portal-shell.is-cyber { height: 100dvh; min-height: 0; overflow: hidden; }
.is-cyber > .shell-main { display: flex; flex-direction: column; height: 100%; min-height: 0; }
.is-cyber .topbar { flex: none; }
.is-cyber .portal-main { display: flex; flex: 1; flex-direction: column; min-height: 0; overflow: hidden; }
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
</style>
