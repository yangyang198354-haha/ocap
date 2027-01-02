<template>
  <ThemeRoot>
    <view v-if="styleOnly" class="styles">
      <view class="ui-indent ui-section ui-between">
        <text class="wb-note">{{ switching ? '保存中…' : '点击卡片即可切换主题' }}</text>
        <button v-if="previous" class="btn btn--compact btn--secondary" :disabled="switching" @click="pickTheme(previous,true)">撤销切换</button>
      </view>
      <view v-for="item in theme.list" :key="item.key" class="theme-option"
            :class="{ 'is-selected': theme.current === item.key }" :data-theme-key="item.key"
            role="button" @click="pickTheme(item.key)">
        <view class="preview" :style="{ background:item.tokens['--hero'] }">
          <image class="sky" :src="'/static/me/' + item.key + '.jpg'" mode="scaleToFill" />
          <image class="sample" src="/static/me/avatar.svg" />
          <view><view v-for="(c,i) in item.swatch" :key="i" class="stripe" :style="{ background:c }" /></view>
        </view>
        <view class="row"><text class="theme-name">{{ item.name }}</text><text v-if="theme.current === item.key" class="tag is-success">✓ 当前使用</text></view>
      </view>
    </view>
    <view v-else>
      <view class="account-list">
        <view class="account-row" role="button" hover-class="account-pressed" @click="navigatePortal('/pages/account/index?tab=security')">
          <view class="account-icon" :style="icons.lock" />账号安全<view class="account-arrow" />
        </view>
        <view class="account-row" role="button" hover-class="account-pressed" @click="navigatePortal('/pages/privacy/index')">
          <view class="account-icon" :style="icons.shield" />{{ MP_USER_TITLES.privacy }}<view class="account-arrow" />
        </view>
      </view>
      <view class="account-list">
        <view class="account-row" role="button" hover-class="account-pressed" @click="navigatePortal(STYLE_URL)">
          <view class="account-icon" :style="icons.colors" />主题外观<text class="account-value current-style">{{ current.name }}</text><view class="account-arrow" />
        </view>
      </view>
      <LogoutButton />
    </view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { useAccountTheme } from '@/utils/accountTheme'
import { MP_USER_TITLES, navigatePortal, STYLE_URL } from '@/utils/menu'
import LogoutButton from '@/components/LogoutButton.vue'

const { theme, current, icons } = useAccountTheme()

const previous = ref('')
const switching = ref(false)
const styleOnly = ref(false)
onLoad(query => {
  styleOnly.value = query?.tab === 'style'
  if (styleOnly.value) uni.setNavigationBarTitle({ title: '主题外观' })
})

async function pickTheme(key, undo=false) {
  const before=theme.current
  if (key === theme.current || switching.value) return
  switching.value = true
  try {
    await theme.select(key)
    previous.value=undo ? '' : before
  } catch (e) {
    uni.showToast({ title: '保存失败', icon: 'none' })
  } finally {
    switching.value = false
  }
}

</script>

<style scoped>
.styles .theme-option { display:block; margin:var(--ui-gap) var(--ui-gutter); padding:var(--ui-inset);border-radius:var(--ui-radius); background:var(--surface); border:2px solid var(--line); }
.styles .is-selected { border-color:var(--accent); }
.preview { position:relative; display:flex; gap:24rpx; align-items:center; height:190rpx; margin-bottom:18rpx; padding:0 24rpx; border-radius:var(--radius-md); overflow:hidden; }
.sky { position:absolute; inset:0; width:100%; height:100%; }
.sample { position:relative; width:94rpx; height:94rpx; border-radius:50%; }
.stripe { position:relative; height:12rpx; width:140rpx; border-radius:8rpx; margin:12rpx 0; }
.stripe:last-child { width:96rpx; }
.row { justify-content:space-between; }
</style>
