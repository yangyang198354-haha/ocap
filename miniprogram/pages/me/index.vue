<template>
  <ThemeRoot>
    <view class="page-head">
      <view class="page-title">我的</view>
      <view class="page-desc">个人资料、房屋信息与系统设置</view>
    </view>
    <view class="card">
      <button v-for="item in MP_USER_ENTRIES" :key="item.key" class="settings-item" @click="navigatePortal(item.url)">
        <text>{{ item.label }}</text>
        <text class="muted" aria-hidden="true">›</text>
      </button>
      <button class="settings-item logout" :disabled="signingOut" @click="logout">退出登录</button>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { MP_USER_ENTRIES, navigatePortal } from '@/utils/menu'
import ThemeRoot from '@/components/ThemeRoot.vue'

const auth = useAuthStore()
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
.settings-item {
  display: flex; align-items: center; justify-content: space-between;
  min-height: 44px; padding: 10px 0; background: transparent;
  border-bottom: 1px solid var(--line); font-size: 15px; color: var(--text);
  border-radius: 0; text-align: left;
}
.settings-item::after { border: 0; }
.logout { color: var(--danger); border-bottom: 0; margin-top: 16px; }
</style>
