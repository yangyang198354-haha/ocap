<template>
  <view class="wb-card">
    <view class="wb-pair">
      <text class="activity-label">{{ title }}</text>
      <text v-if="long" class="wb-link" @click="expanded=!expanded">{{ expanded?'收起全文 ⌃':'展开全文 ﹀' }}</text>
    </view>
    <view class="activity-prose" :class="{excerpt:long && !expanded}">{{ text || '暂无补充说明' }}</view>
    <view v-if="files && files.length" class="activity-files">
      <view class="wb-pair"><text class="wb-title">相关附件 · {{ files.length }} 份</text><text class="wb-note">点击预览</text></view>
      <WorkFiles :files="files" readonly />
    </view>
  </view>
</template>
<script setup>
import { computed,ref } from 'vue'
import WorkFiles from './WorkFiles.vue'
const props=defineProps({title:String,text:String,files:Array})
const expanded=ref(false)
const long=computed(()=>props.text?.length>72 || props.text?.includes('\n'))
</script>
<style scoped>
.activity-label{border-left:6rpx solid var(--accent);padding-left:12rpx;font-size:32rpx;font-weight:650}
.activity-prose{margin-top:16rpx;white-space:pre-wrap;word-break:break-all;font-size:28rpx;line-height:1.85}
.excerpt{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.activity-files{border-top:1px solid var(--line);margin-top:24rpx;padding-top:24rpx}
</style>
