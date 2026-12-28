<template>
  <view class="resolutions">
    <view v-if="poll.my_response" class="ui-help">你已提交</view>
    <template v-if="result">
      <view class="wb-pair res-section"><text>{{ poll.kind==='REP_VOTE' ? '表决结果' : '汇总结果' }}</text><text v-if="poll.kind==='SURVEY'" class="wb-note">{{ result.responses }} 份意见</text><text v-else class="wb-note">已参与 {{ result.responses }} / {{ result.participants }}</text></view>
      <view v-for="q in questions" :key="q.id" class="wb-card">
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
          <view class="vote-bar">
            <view class="vote-agree" :style="{width:q.share.agreePct+'%'}" />
            <view class="vote-disagree" :style="{width:q.share.disagreePct+'%'}" />
            <view class="vote-abstain" :style="{width:q.share.abstainPct+'%'}" />
          </view>
          <view v-if="q.passed!=null" class="res-rule">表决基数 {{ q.denominator }} 人，至少 {{ q.requiredVotes }} 票同意通过 · {{ q.passed?'已通过':'未通过' }}</view>
        </view>
        <view v-else-if="q.qtype==='SCORE'" class="wb-note">平均分 {{ q.average ?? '—' }} · {{ q.count }} {{ poll.kind==='SURVEY'?'份评分':'人评分' }}</view>
        <view v-else class="wb-note">共 {{ q.count }} 条文本回答</view>
        <view v-if="q.qtype==='MULTI'" class="ui-help">多选题按{{ poll.kind==='SURVEY'?'意见份数':'参与人数' }}计算，比例之和可能超过 100%。</view>
      </view>
    </template>
    <view v-else class="wb-empty" @click="$emit('retry')">重新加载结果 ›</view>
    <view v-if="poll.status==='CLOSED' && poll.kind==='REP_VOTE'" class="wb-card">
      <view class="res-subtitle">参与人员名单</view>
      <Participants :row="row" poll detail />
    </view>
    <SurveyUnits v-else-if="poll.status==='CLOSED' && poll.kind==='SURVEY'" :key="poll.id" :poll-id="poll.id" :count="result?.responses" />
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
import { voteShare } from '@/utils/voteShare'
import { computed } from 'vue'
import Participants from './Participants.vue'
import SurveyUnits from '../polls/SurveyUnits.vue'
const props=defineProps({ poll: Object, result: Object })
const questions=computed(()=>(props.result?.questions || []).map(q=>q.counts ? {
  ...q, requiredVotes:Math.floor(q.denominator/2)+1,
  share:voteShare({agree:q.counts.AGREE,disagree:q.counts.DISAGREE,abstain:q.counts.ABSTAIN})
} : q))
const row=computed(()=>({id:props.poll.id, participation:{voted:props.result?.responses,expected:props.result?.participants}}))
defineEmits(['retry'])
</script>
