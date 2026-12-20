<template>
  <view class="portal-tabs" role="navigation" aria-label="主导航">
    <view class="portal-track" aria-hidden="true">
      <view class="portal-indicator" :class="{ 'is-moving': from >= 0 }" :style="indicatorStyle" />
    </view>
    <button v-for="tab in MP_BOTTOM_TABS" :key="tab.path" class="portal-tab"
      :class="{ 'is-active': active(tab) }" :aria-current="active(tab) ? 'page' : undefined"
      @click="navigatePortal(tab.path)">
      <image class="portal-tab-icon" :src="icon(tab)" mode="aspectFit" aria-hidden="true" />
      <text>{{ tab.label }}</text>
    </button>
  </view>
</template>

<script setup>
import { computed } from 'vue'
import { MP_BOTTOM_TABS, navigatePortal } from '@/utils/menu'
import { useThemeStore } from '@/store/theme'

const props = defineProps({ path: { type: String, required: true }, from: { type: Number, default: -1 } })
const theme = useThemeStore()

const active = (tab) => tab.path === props.path || tab.children?.includes(props.path)
const indicatorStyle = computed(() => ({
  width: 100 / MP_BOTTOM_TABS.length + '%',
  transform: 'translateX(' + MP_BOTTOM_TABS.findIndex(active) * 100 + '%)',
  '--tab-from': props.from * 100 + '%'
}))
const icon = (tab) => `/static/navigation/${tab.icon}-${theme.current}-${active(tab) ? 'active' : 'idle'}.png`
</script>

<style scoped>
.portal-tabs {
  position: fixed; bottom: 0; left: 0; right: 0; z-index: 20;
  display: flex; padding: 4px 4px calc(4px + env(safe-area-inset-bottom));
  background: var(--overlay); border-top: 1px solid var(--line); box-sizing: border-box;
}
.portal-track { position: absolute; left: 4px; right: 4px; top: 4px; height: 55px; pointer-events: none; }
.portal-indicator { height: 100%; }
.portal-indicator::before {
  content: ''; position: absolute; inset: 0 4px; border-radius: var(--radius-btn);
  background: var(--glass); border-top: 2px solid var(--accent);
}
.portal-indicator.is-moving { animation: portal-slide 240ms cubic-bezier(.22,.75,.22,1); }
@keyframes portal-slide { from { transform: translateX(var(--tab-from)); } }
@media (prefers-reduced-motion: reduce) {
  .portal-indicator.is-moving { animation: none; }
}
.portal-tab {
  position: relative; flex: 1; background: transparent; color: var(--muted); line-height: 1.4;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 2px; min-height: 55px; border-radius: var(--radius-btn); padding: 4px 0; font-size: 11px;
}
.portal-tab::after { border: 0; }
.portal-tab.is-active { color: var(--accent-text); font-weight: 650; }
.portal-tab-icon { width: 20px; height: 20px; }
</style>
