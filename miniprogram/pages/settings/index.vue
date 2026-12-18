<template>
  <ThemeRoot>
    <view class="card muted">选择外观后立即生效</view>
    <view v-for="item in theme.list" :key="item.key" class="card theme-option"
      :class="{ 'is-selected':theme.current === item.key }" :data-theme-key="item.key" @click="pickTheme(item.key)">
      <view class="preview" :style="{ background:item.tokens['--hero'] || item.swatch[2] }">
        <image class="sky" :src="'/static/me/' + item.key + '.svg'" mode="scaleToFill" />
        <image class="sample" src="/static/me/avatar.svg" />
        <view><view v-for="(c,i) in item.swatch" :key="i" class="stripe" :style="{background:c}" /></view>
      </view>
      <view class="row"><text class="theme-name">{{ item.name }}</text><text v-if="theme.current === item.key" class="tag is-success">✓ 已选</text></view>
    </view>
  </ThemeRoot>
</template>
<script setup>
import { ref } from 'vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { useThemeStore } from '@/store/theme'
const theme = useThemeStore()
const busy = ref(false)
async function pickTheme(key) {
  if (key === theme.current || busy.value) return
  busy.value = true
  try { await theme.select(key) }
  catch { uni.showToast({ title:'保存失败', icon:'none' }) }
  finally { busy.value = false }
}
</script>
<style scoped>
.card.theme-option { display:block; padding:20rpx; border:2px solid var(--line); }
.card.is-selected { border-color:var(--accent); }
.preview { position:relative; display:flex; gap:24rpx; align-items:center; height:190rpx; margin-bottom:18rpx; padding:0 24rpx; border-radius:var(--radius-md); overflow:hidden; }
.sky { position:absolute; inset:0; width:100%; height:100%; }
.sample { position:relative; width:94rpx; height:94rpx; border-radius:50%; }
.stripe { position:relative; height:12rpx; width:140rpx; border-radius:8rpx; margin:12rpx 0; }
.stripe:last-child { width:96rpx; }
.row { justify-content:space-between; }
</style>
