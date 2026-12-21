<template>
  <view class="theme-root" :class="[`theme-${theme.current}`, { 'theme-root--auth': auth, 'theme-root--portal': showTabs }]" :style="theme.cssVarsText">
    <view class="portal-content" :class="motion ? 'portal-' + motion.name : (detail ? 'portal-push' : '')">
      <slot />
    </view>
    <PortalTabs v-if="showTabs" :path="path" :from="motion ? motion.from : -1" />
  </view>
</template>

<script setup>
// MOD-028 / IFC-149：注入当前风格的 CSS 变量，并同步原生 tabBar / 导航栏。
import { computed, onMounted, watch } from 'vue'
import { useThemeStore } from '@/store/theme'
import { getToken } from '@/utils/http'
import { MP_BOTTOM_TABS } from '@/utils/menu'
import { isPortalDetail } from '@/utils/portalMotion'
import PortalTabs from './PortalTabs.vue'

const theme = useThemeStore()
const props = defineProps({ auth: Boolean, hideTabs: Boolean, motion: Object })
const stack = typeof getCurrentPages === 'function' ? getCurrentPages() : []
const page = stack[stack.length - 1]
const detail = !props.auth && isPortalDetail(stack)
const path = page?.route ? `/${page.route}` : ''
const showTabs = computed(() => Boolean(MP_BOTTOM_TABS.some(tab => tab.path === path) && !props.auth && !props.hideTabs && getToken()))

onMounted(() => {
  theme.applyNative(theme.current)
  // #ifndef MP-WEIXIN
  if (MP_BOTTOM_TABS.some(tab => tab.path === path)) uni.hideTabBar?.({ animation: false })
  // #endif
})
watch(() => theme.current, (key) => theme.applyNative(key))
</script>

<style>
/* padding-top 阻断首个子元素的 margin 折叠：折叠后卡片外边距会跑到 .theme-root 背景之外，露出 page 默认底色（浅色横条） */
.theme-root { min-height: 100vh; padding-top: 1rpx; box-sizing: border-box; background: var(--bg); color: var(--text); font-family: var(--font); }
.theme-root--portal { padding-bottom: calc(64px + env(safe-area-inset-bottom)); }

/* 结束后释放 transform，避免固定定位的浮层和键盘工具栏改变参照系。 */
.portal-content { animation-timing-function: cubic-bezier(.22,.75,.22,1); }
.portal-leave-left, .portal-leave-right, .portal-recede { animation-fill-mode: forwards; }
.portal-enter-right { animation-name: portal-enter-right; animation-duration: 240ms; }
.portal-enter-left { animation-name: portal-enter-left; animation-duration: 240ms; }
.portal-leave-left { animation-name: portal-leave-left; animation-duration: 240ms; }
.portal-leave-right { animation-name: portal-leave-right; animation-duration: 240ms; }
@keyframes portal-enter-right { from { opacity: 0; transform: translateX(24px); } }
@keyframes portal-enter-left { from { opacity: 0; transform: translateX(-24px); } }
@keyframes portal-leave-left { to { opacity: 0; transform: translateX(-24px); } }
@keyframes portal-leave-right { to { opacity: 0; transform: translateX(24px); } }

/* 原生栈负责整页推入和手势返回，内容只做短距离跟随，避免两次整屏滑动。 */
.portal-push { animation-name: portal-push; animation-duration: 320ms; }
.portal-recede { animation-name: portal-recede; animation-duration: 320ms; }
.portal-restore { animation-name: portal-restore; animation-duration: 260ms; }
@keyframes portal-push { from { transform: translateX(16%); opacity: .7; } }
@keyframes portal-recede { to { transform: translateX(-16%) scale(.97); opacity: .68; } }
@keyframes portal-restore { from { transform: translateX(-16%) scale(.97); opacity: .68; } }
@media (prefers-reduced-motion: reduce) {
  .theme-root .portal-content { animation: none; }
}
</style>
