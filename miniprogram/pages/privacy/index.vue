<template>
  <ThemeRoot>
    <view class="page-head">
      <view class="page-eyebrow">PRIVACY</view>
      <view class="page-title">{{ MP_USER_TITLES.privacy }}</view>
      <view class="page-desc">赛博@红枫岭 · 版本 {{ PRIVACY_VERSION }}</view>
    </view>
    <view v-for="section in PRIVACY_SECTIONS" :key="section.title" class="card">
      <view class="title">{{ section.title }}</view>
      <view class="privacy-copy">{{ section.text }}</view>
    </view>
    <view class="card"><button class="btn btn--secondary" @click="back">返回</button></view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import { MP_USER_TITLES } from '@/utils/menu'
import { PRIVACY_SECTIONS, PRIVACY_VERSION } from '@/utils/privacy'
function back() { uni.navigateBack({ delta: 1 }) }
</script>

<style scoped>
.privacy-copy { margin-top: 16rpx; font-size: 28rpx; line-height: 1.9; color: var(--text); overflow-wrap: break-word; }
</style>
