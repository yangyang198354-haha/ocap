<template>
  <ThemeRoot>
    <view class="page-head">
      <view class="page-eyebrow">PRIVACY</view>
      <view class="page-title">{{ MP_USER_TITLES.privacy }}</view>
      <view class="page-desc">赛博红枫 · 版本 {{ PRIVACY_VERSION }}</view>
    </view>
    <view v-if="profile" class="account-list">
      <RealNameControl :profile="profile" @busy="saving = $event" @saved="updateProfile" />
      <view v-if="profile.id" class="account-row preview" role="button" @click="preview">
        预览我的主页<view class="account-arrow" />
      </view>
    </view>
    <view v-for="section in PRIVACY_SECTIONS" :key="section.title" class="card">
      <view class="title">{{ section.title }}</view>
      <view class="privacy-copy">{{ section.text }}</view>
    </view>
    <view class="card"><button class="btn btn--secondary" @click="back">返回</button></view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { api, getToken } from '@/utils/api'
import RealNameControl from '@/components/RealNameControl.vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { MP_USER_TITLES } from '@/utils/menu'
import { PRIVACY_SECTIONS, PRIVACY_VERSION } from '@/utils/privacy'
const profile = ref(null)
const saving = ref(false)
function updateProfile(data) { Object.assign(profile.value, data) }
function preview() {
  if (!saving.value) uni.navigateTo({ url: '/pages/account/user?id=' + profile.value.id })
}
onShow(async () => {
  // 登录页也可阅读隐私指引，匿名访问不加载账号资料。
  if (!getToken()) { profile.value = null; return }
  if (saving.value) return
  try { profile.value = await api.profile() }
  catch { profile.value = null }
})
function back() { uni.navigateBack({ delta: 1 }) }
</script>

<style scoped>
.preview { border-top: 1px solid var(--line); }
.privacy-copy { margin-top: 16rpx; font-size: 28rpx; line-height: 1.9; color: var(--text); overflow-wrap: break-word; }
</style>
