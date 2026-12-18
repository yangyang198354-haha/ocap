<template>
  <view class="account-list">
    <button class="logout" :disabled="signingOut" @click="confirmLogout">退出登录</button>
  </view>
</template>
<script setup>
import { ref } from 'vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
const auth = useAuthStore()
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
.account-list .logout { width:100%; color:var(--danger); background:transparent; border:0; min-height:96rpx; font-size:30rpx; }
.logout::after { border:none; }
</style>
