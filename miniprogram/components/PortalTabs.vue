<template>
  <view class="portal-tabs" role="navigation" aria-label="主导航">
    <button v-for="tab in MP_BOTTOM_TABS" :key="tab.path" class="portal-tab"
      :class="{ 'is-active': active(tab) }" :aria-current="active(tab) ? 'page' : undefined"
      @click="navigatePortal(tab.path)">
      <image class="portal-tab-icon" :src="icon(tab)" mode="aspectFit" aria-hidden="true" />
      <text>{{ tab.label }}</text>
    </button>
  </view>
</template>

<script setup>
import { MP_BOTTOM_TABS, navigatePortal } from '@/utils/menu'
import { useThemeStore } from '@/store/theme'

const props = defineProps({ path: { type: String, required: true } })
const theme = useThemeStore()

const active = (tab) => tab.path === props.path || tab.children?.includes(props.path)
const icon = (tab) => `/static/navigation/${tab.icon}-${theme.current}-${active(tab) ? 'active' : 'idle'}.png`
</script>

<style scoped>
.portal-tabs {
  position: fixed; bottom: 0; left: 0; right: 0; z-index: 20;
  display: flex; padding: 4px 4px calc(4px + env(safe-area-inset-bottom));
  background: var(--overlay); border-top: 1px solid var(--line); box-sizing: border-box;
}
.portal-tab {
  flex: 1; background: transparent; color: var(--muted); line-height: 1.4;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 2px; min-height: 55px; border-radius: var(--radius-btn); padding: 4px 0; font-size: 11px;
}
.portal-tab::after { border: 0; }
.portal-tab.is-active { color: var(--accent-text); background: var(--glass); font-weight: 650; }
.portal-tab-icon { width: 20px; height: 20px; }
</style>
