<template>
  <view class="wb-card">
    <view class="wb-pair" role="button" :aria-expanded="expanded" @click="toggle">
      <text class="wb-title">参与的专有部分</text>
      <view class="wb-link">{{ expanded?'收起':'展开' }} <view class="roster-chevron" :class="{up:expanded}" aria-hidden="true" /></view>
    </view>
    <template v-if="expanded">
      <template v-if="roster.total!==null">
        <view class="wb-note">仅公开参与的专有部分，不公开提交人和具体意见。</view>
        <view v-if="count>roster.total" class="wb-note">部分历史反馈无法确认专有部分，未计入名单。</view>
        <view class="building-filter">
          <button v-for="(b,i) in buildings" :key="i" class="wb-button small" :class="{main:b.value===roster.selected}"
            @click="select(b.value)">{{ b.label }}</button>
        </view>
        <view v-if="roster.count!==null" class="wb-note">共 {{ roster.count }} 个专有部分</view>
        <view v-for="group in groups" :key="group.label">
          <view class="wb-pair"><text>{{ group.label }}</text><text class="wb-note">{{ group.count }} 户</text></view>
          <view class="unit-grid">
            <view v-for="(u,i) in group.rows" :key="i" class="unit-cell">{{ u.specific_part }}</view>
          </view>
        </view>
      </template>
      <RosterMore :roster="roster" @more="load" />
    </template>
  </view>
</template>
<script setup>
import { computed, reactive, ref } from 'vue'
import { api } from '@/utils/api'
import RosterMore from '@/components/RosterMore.vue'
import { createRoster, newRoster, unitGroups } from '../../../shared/participant-roster.mjs'

const props = defineProps({ pollId: [Number, String], count: Number })
const expanded = ref(false)
const roster = reactive(newRoster())
const { load, select } = createRoster(roster, params => api.pollParticipants(props.pollId, params))
const buildings = computed(() => [{ value: '', label: '全部' }, ...roster.buildings])
const groups = computed(() => unitGroups(roster))
function toggle() {
  expanded.value = !expanded.value
  if (expanded.value && roster.count === null) load()
}
</script>
<style scoped>
.building-filter{display:flex;flex-wrap:wrap;gap:12rpx;margin:18rpx 0}
.building-filter .wb-button{margin:0;flex:none;width:auto}
.unit-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8rpx;margin:10rpx 0}
.unit-cell{background:var(--bg);border-radius:var(--radius-md);padding:10rpx 6rpx;text-align:center;word-break:break-all;font-size:26rpx}
</style>
