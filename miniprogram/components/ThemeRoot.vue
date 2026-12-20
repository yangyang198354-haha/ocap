<template>
  <view class="theme-root" :class="[`theme-${theme.current}`, { 'theme-root--auth': auth, 'theme-root--portal': showTabs }]" :style="theme.cssVarsText">
    <slot />
    <PortalTabs v-if="showTabs" :path="path" />
  </view>
</template>

<script setup>
// MOD-028 / IFC-149：注入当前风格的 CSS 变量，并同步原生 tabBar / 导航栏。
import { computed, onMounted, watch } from 'vue'
import { useThemeStore } from '@/store/theme'
import { getToken } from '@/utils/http'
import { MP_BOTTOM_TABS } from '@/utils/menu'
import PortalTabs from './PortalTabs.vue'

const theme = useThemeStore()
const props = defineProps({ auth: Boolean, hideTabs: Boolean })
const page = typeof getCurrentPages === 'function' ? getCurrentPages().slice(-1)[0] : null
const path = page?.route ? `/${page.route}` : ''
const showTabs = computed(() => Boolean(MP_BOTTOM_TABS.some(tab => tab.path === path) && !props.auth && !props.hideTabs && getToken()))

onMounted(() => {
  theme.applyNative(theme.current)
  if (MP_BOTTOM_TABS.some(tab => tab.path === path)) uni.hideTabBar?.({ animation: false })
})
watch(() => theme.current, (key) => theme.applyNative(key))
</script>

<style>
/* padding-top 阻断首个子元素的 margin 折叠：折叠后卡片外边距会跑到 .theme-root 背景之外，露出 page 默认底色（浅色横条） */
.theme-root { min-height: 100vh; padding-top: 1rpx; box-sizing: border-box; background: var(--bg); color: var(--text); font-family: var(--font); }
.theme-root--portal { padding-bottom: calc(64px + env(safe-area-inset-bottom)); }
</style>
