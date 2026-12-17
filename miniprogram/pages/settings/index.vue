<template>
  <ThemeRoot>
    <view v-if="styleOnly" class="account-list">
      <view v-for="item in theme.list" :key="item.key" class="account-row theme-option"
            :class="{ 'is-selected': theme.current === item.key }" :data-theme-key="item.key"
            role="button" @click="pickTheme(item.key)">
        <view class="theme-swatch"><view v-for="(c, i) in item.swatch" :key="i" class="swatch-tone" :style="{ background: c }" /></view>
        <text class="theme-name">{{ item.name }}</text>
        <text v-if="theme.current === item.key" class="account-value selected">当前使用 ✓</text>
      </view>
    </view>
    <view v-else>
      <view class="account-list">
        <view class="account-row" role="button" hover-class="account-pressed" @click="navigatePortal('/pages/account/index?tab=security')">
          <view class="account-icon" :style="icons.lock" />账号与安全<view class="account-arrow" />
        </view>
        <view class="account-row" role="button" hover-class="account-pressed" @click="navigatePortal('/pages/privacy/index')">
          <view class="account-icon" :style="icons.shield" />隐私保护<view class="account-arrow" />
        </view>
      </view>
      <view class="account-list">
        <view class="account-row" role="button" hover-class="account-pressed" @click="navigatePortal(STYLE_URL)">
          <view class="account-icon" :style="icons.colors" />界面风格<text class="account-value current-style">{{ current.name }}</text><view class="account-arrow" />
        </view>
      </view>
      <view class="account-list">
        <button class="logout" :disabled="signingOut" @click="confirmLogout">退出登录</button>
      </view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { useAccountTheme } from '@/utils/accountTheme'
import { navigatePortal, STYLE_URL } from '@/utils/menu'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'

const { theme, current, icons } = useAccountTheme()
const auth = useAuthStore()
const switching = ref(false)
const styleOnly = ref(false)
onLoad(query => {
  styleOnly.value = query?.tab === 'style'
  if (styleOnly.value) uni.setNavigationBarTitle({ title: '界面风格' })
})

async function pickTheme(key) {
  if (key === theme.current || switching.value) return
  switching.value = true
  try {
    await theme.select(key)
  } catch (e) {
    uni.showToast({ title: '保存失败', icon: 'none' })
  } finally {
    switching.value = false
  }
}

function confirmLogout() {
  uni.showModal({
    title: '退出登录', content: '确认退出当前账号？', confirmText: '退出',
    success: result => { if (result.confirm) logout() }
  })
}

const signingOut = ref(false)

async function logout() {
  if (signingOut.value) return
  signingOut.value = true
  try { await api.logout() }
  catch { /* 退出本机登录状态不依赖网络。 */ }
  finally {
    auth.clear()
    uni.reLaunch({ url: '/pages/login/index' })
    signingOut.value = false
  }
}
</script>

<style scoped>
.account-list .logout { width: 100%; color: var(--danger); background: transparent; border: 0; min-height: 108rpx; font-size: 30rpx; }
.logout::after { border: 0; }
.account-list .theme-option { flex-direction: row; gap: 20rpx; padding: 0; border: 0; border-radius: 0; background: transparent; }
.account-row .selected { color: var(--accent-text); }
</style>
