<template>
  <view class="activity-head">
    <image class="activity-sky" mode="aspectFill" :src="'/static/profile/'+theme.current+'.png'" />
    <view class="activity-info">
      <view class="activity-meta">
        <text>{{ source }}</text>
        <text class="wb-tag" :class="status">{{ label }}</text>
        <text v-if="number">{{ number }}</text>
      </view>
      <view class="activity-title">{{ title }}</view>
      <view v-if="creator || start">{{ creator }}{{ creator && start ? ' · ' : '' }}{{ start ? formatDateTime(start)+' 发起' : '' }}</view>
      <view v-if="deadline">{{ formatDateTime(deadline) }} 截止</view>
    </view>
  </view>
</template>
<script setup>
import { useThemeStore } from '@/store/theme'
import { formatDateTime } from '@/utils/labels'
defineProps({ source:String, status:String, label:String, number:String, title:String, creator:String, start:String, deadline:String })
const theme=useThemeStore()
</script>
<style scoped>
.activity-head{position:relative;overflow:hidden;border-radius:var(--radius-md);margin-bottom:20rpx;background:var(--bg)}
.activity-sky{position:absolute;width:100%;height:100%;opacity:.65}
.activity-info{position:relative;line-height:1.75;font-size:24rpx;padding:32rpx 24rpx 46rpx;word-break:break-all;background:linear-gradient(100deg,var(--bg) 8%,var(--bg) 34%,transparent 100%)}
.activity-meta{display:flex;align-items:center;gap:14rpx;color:var(--accent);font-weight:600;flex-wrap:wrap}
.activity-title{font-size:40rpx;font-weight:700;line-height:1.45;margin:18rpx 0}
</style>
