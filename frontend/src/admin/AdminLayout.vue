<template>
  <div class="admin-shell shell" :class="{ 'is-resizing': resizing, 'is-compact': collapsed }" :style="{ '--side-w': collapsed ? '76px' : `${sidebarWidth}px` }">
    <div class="admin-sidebar-frame">
      <aside class="side admin-side">
        <router-link to="/admin" class="side-brand admin-brand" :aria-label="ADMIN_BRAND_TITLE">
          <BrandMark :size="40" />
          <span class="admin-brand-copy">
            <BrandWordmark class="side-brand-name brand-wordmark" />
            <span class="admin-brand-label">管理后台</span>
          </span>
        </router-link>
        <SideNav :menu="ADMIN_MENU" :sections="sections" :compact="collapsed" @expand="toggleSidebar" aria-label="管理端导航" />
        <CyberLink v-if="!collapsed" admin />
      </aside>
      <div v-if="!collapsed" class="sidebar-resizer" role="separator" aria-label="调整导航栏宽度" aria-orientation="vertical"
           tabindex="0" :aria-valuemin="180" :aria-valuemax="maxSidebarWidth()" :aria-valuenow="sidebarWidth"
           @pointerdown="startResize" @keydown="resizeWithKeyboard" />
    </div>
    <div class="shell-main">
      <header class="admin-bar">
        <div class="admin-bar-inner">
          <button type="button" class="admin-menu-btn" aria-label="打开导航" :aria-expanded="drawerOpen" @click="drawerOpen = true">
            <svg width="18" height="14" viewBox="0 0 18 14" aria-hidden="true">
              <path d="M1 1h16M1 7h16M1 13h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
            </svg>
          </button>
          <button type="button" class="desktop-nav-toggle" :aria-label="collapsed ? '展开导航' : '收起导航'"
                  :title="collapsed ? '展开导航' : '收起导航'" :aria-expanded="!collapsed" @click="toggleSidebar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <rect x="3" y="3" width="18" height="18" rx="2" /><path d="M9 3v18" />
              <path :d="collapsed ? 'm13 9 3 3-3 3' : 'm16 9-3 3 3 3'" />
            </svg>
          </button>
          <div class="admin-location">
            <span class="admin-parent">{{ parentLabel }} <span aria-hidden="true">/</span></span>
            <strong class="shell-caption" :title="caption">{{ caption }}</strong>
          </div>
          <ThemeSwitch admin />
          <AdminUserMenu />
        </div>
      </header>
      <main class="layout-main" :class="{ 'business-page': route.path !== '/admin/home' }">
        <router-view />
      </main>
    </div>
    <el-drawer v-model="drawerOpen" direction="ltr" :with-header="false" size="min(280px, 85vw)" class="admin-drawer" title="管理端导航">
      <button class="admin-drawer-close" type="button" aria-label="关闭导航" @click="drawerOpen = false">×</button>
      <router-link to="/admin" class="side-brand admin-brand" :aria-label="ADMIN_BRAND_TITLE">
        <BrandMark :size="40" />
        <span class="admin-brand-copy">
          <BrandWordmark class="side-brand-name brand-wordmark" />
          <span class="admin-brand-label">管理后台</span>
        </span>
      </router-link>
      <SideNav :menu="ADMIN_MENU" :sections="sections" id-prefix="admin-drawer-sub" aria-label="管理端导航（抽屉）" />
    </el-drawer>
  </div>
</template>

<script setup>
import './styles/admin.css'
import './styles/records.css'
import CyberLink from '@/layout/CyberLink.vue'
import ThemeSwitch from '@/layout/ThemeSwitch.vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ADMIN_BRAND_TITLE } from '@/brand/brand'
import BrandMark from '@/brand/BrandMark.vue'
import BrandWordmark from '@/brand/BrandWordmark.vue'
import SideNav from '@/layout/SideNav.vue'
import { ADMIN_MENU, resolveActive } from '@/layout/menus'
import { useIsWide } from '@/layout/useBreakpoint'
import AdminUserMenu from './AdminUserMenu.vue'

const route = useRoute()
const active = computed(() => resolveActive(ADMIN_MENU, route.path))
const sections = { registry: '社区治理', finance: '业务管理', audit: '系统与服务' }
const parentLabel = computed(() => {
  if (active.value.leaf) return active.value.node.label
  return active.value.node && active.value.node.key !== 'admin.home' ? sections.registry : '管理后台'
})
const caption = computed(() => {
  if (route.params?.id && active.value.leaf?.key === 'content.posts') return '编辑内容'
  return active.value.leaf?.label || active.value.node?.label || '管理后台'
})
const drawerOpen = ref(false)
const isWide = useIsWide('(min-width: 1001px)')

const STORAGE_KEY = 'ocap_admin_sidebar'
let saved = {}
try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') || {} } catch { /* 使用默认布局 */ }
function maxSidebarWidth() { return !isWide.value ? 400 : Math.max(180, Math.min(400, Math.floor(window.innerWidth * .35))) }
function clampWidth(width) { return Math.round(Math.max(180, Math.min(maxSidebarWidth(), width))) }
const sidebarWidth = ref(clampWidth(Number.isFinite(saved.width) ? saved.width : 226))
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
function onWindowResize() {
  if (isWide.value) sidebarWidth.value = clampWidth(sidebarWidth.value)
}
window.addEventListener('resize', onWindowResize)
onBeforeUnmount(() => { stopResize(); window.removeEventListener('resize', onWindowResize) })

// 点击二级项后自动关闭抽屉（AC-231-03）；窗口变宽时关闭（AC-231-04）
watch(() => route.fullPath, () => { drawerOpen.value = false })
watch(isWide, (wide) => {
  stopResize()
  if (wide) {
    drawerOpen.value = false
    onWindowResize()
  }
})
</script>

<style scoped>
.admin-shell > .shell-main { grid-column: 2; }
.admin-sidebar-frame { position: sticky; top: 0; height: 100vh; min-width: 0; }
.admin-side { width: 100%; }
.sidebar-resizer { position: absolute; inset: 0 -4px 0 auto; width: 8px; z-index: 20; cursor: col-resize; touch-action: none; }
.sidebar-resizer:hover, .sidebar-resizer:focus-visible, .is-resizing .sidebar-resizer { background: color-mix(in srgb, var(--accent) 40%, transparent); }
.desktop-nav-toggle { display: inline-flex; align-items: center; justify-content: center; min-width: var(--hit-min); min-height: var(--hit-min); cursor: pointer; color: var(--text); background: var(--surface); border: var(--border-control); border-radius: var(--radius-btn); }
.admin-shell.is-resizing { cursor: col-resize; user-select: none; }
@media (max-width: 1000px) { .admin-sidebar-frame, .desktop-nav-toggle { display: none; } }

.admin-brand { container-type: inline-size; }
.admin-brand-copy { display: grid; gap: 3px; min-width: 0; line-height: 1.15; }
.admin-brand-label { color: var(--muted); font-size: 12px; font-weight: 500; }
</style>
