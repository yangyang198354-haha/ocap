<template>
  <nav class="tabbar" aria-label="主导航">
    <router-link v-for="tab in tabs" :key="tab.to" :to="tab.to" :class="{ 'is-active': isActive(tab.to) }">
      <UiIcon :name="tab.icon" />
      <span>{{ tab.label }}</span>
    </router-link>
  </nav>
</template>

<script setup>
import { useRoute } from 'vue-router'
import { PORTAL_TITLES } from '@/layout/menus'
import UiIcon from './UiIcon.vue'

const route = useRoute()

const tabs = [
  { label: '首页', to: '/', icon: 'home' },
  { label: '信息公开', to: '/info', icon: 'doc' },
  { label: PORTAL_TITLES.cyber, to: '/cyber', icon: 'orbit' },
  { label: '我的', to: '/me', icon: 'user' }
]

// 当前项：路径前缀匹配，'/' 仅精确匹配
const isActive = (to) => (to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(`${to}/`))
</script>

<style scoped>
@media (max-width:767.98px) {
  html[data-theme] .portal-shell .tabbar a { margin-inline:4px; min-height:55px; box-sizing:border-box; border:0; border-top:2px solid transparent; box-shadow:none }
  html[data-theme] .portal-shell .tabbar a.is-active { background:var(--glass); border-top-color:var(--accent); color:var(--accent-text) }
}
</style>
