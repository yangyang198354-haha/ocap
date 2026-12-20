<template>
  <view class="wb resolutions">
    <view class="res-overview">
      <view class="wb-pair"><view class="res-source"><view class="res-group-icon" />{{ poll.kind==='REP_VOTE' ? '业主代表决议' : '意见收集' }}</view><text class="wb-tag CLOSED">已结束</text></view>
      <view class="res-heading">{{ poll.title }}</view>
      <view class="wb-note">{{ formatDateTime(poll.deadline) }} 截止</view>
    </view>
    <view v-if="poll.my_response" class="ui-help">你已提交</view>
    <template v-if="result">
      <view class="wb-pair res-section"><text>{{ poll.kind==='REP_VOTE' ? '表决结果' : '汇总结果' }}</text><text class="wb-note">已参与 {{ result.responses }} / {{ result.participants }}</text></view>
      <view v-for="q in result.questions" :key="q.id" class="wb-card">
        <view class="wb-title">{{ q.title }}</view>
        <view v-if="q.options">
          <view v-for="o in q.options" :key="o.value" class="res-option">
            <view class="wb-pair"><text>{{ o.value }}</text><text>{{ o.count }} 票 · {{ o.percentage }}%</text></view>
            <view class="res-track"><view class="res-progress" :style="{width:o.percentage+'%'}" /></view>
          </view>
        </view>
        <view v-else-if="q.counts">
          <view class="res-counts">
            <view><text>{{ q.counts.AGREE }}</text>同意</view>
            <view><text>{{ q.counts.DISAGREE }}</text>反对</view>
            <view><text>{{ q.counts.ABSTAIN }}</text>弃权</view>
          </view>
          <view v-if="q.passed!=null" class="res-rule">表决基数 {{ q.denominator }} 人 · {{ q.passed?'已通过':'未通过' }}</view>
        </view>
        <view v-else-if="q.qtype==='SCORE'" class="wb-note">平均分 {{ q.average ?? '—' }} · {{ q.count }} 人评分</view>
        <view v-else class="wb-note">共 {{ q.count }} 条文本回答</view>
        <view v-if="q.qtype==='MULTI'" class="ui-help">多选题按参与人数计算，比例之和可能超过 100%。</view>
      </view>
    </template>
    <view v-else class="wb-empty" @click="$emit('retry')">重新加载结果 ›</view>
    <view v-if="poll.description" class="wb-card"><view class="res-subtitle">说明</view><view class="res-prose">{{ poll.description }}</view></view>
    <view v-if="poll.kind==='REP_VOTE'" class="wb-card">
      <view class="res-subtitle">决议过程</view>
      <view class="wb-step APPROVED">发起业主代表表决<view class="wb-note">{{ formatDateTime(poll.created_at) }}</view></view>
      <view class="wb-step APPROVED">表决结束<view class="wb-note">{{ formatDateTime(poll.deadline) }}</view></view>
    </view>
    <view v-if="poll.kind==='REP_VOTE'" class="wb-empty">代表表决记录 · P-{{ poll.id }}</view>
  </view>
</template>
<script setup>
import { formatDateTime } from '@/utils/labels'
defineProps({ poll: Object, result: Object })
defineEmits(['retry'])
</script>
