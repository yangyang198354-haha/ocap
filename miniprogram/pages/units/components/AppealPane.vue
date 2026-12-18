<template>
  <view>
    <view v-if="!onlyResident && units.length" class="card">
      <view class="title">当前有效关系</view>
      <view v-for="unit in units" :key="unit.unit_id" class="list-item card-head">
        {{ unit.specific_part }} <text class="tag">{{ unit.role_label }}</text>
      </view>
    </view>
    <view v-if="error" class="card" @click="load">记录加载失败，点击重试</view>
    <view v-else-if="!groups" class="card muted">正在加载记录…</view>
    <view v-for="group in groups" v-else :key="group.key" class="card">
      <view class="title">{{ group.title }}</view>
      <view v-if="!group.rows.length" class="muted">{{ group.empty }}</view>
      <view v-for="item in group.rows" :key="item.id" class="list-item">
        <view class="card-head">{{ item.unit?.specific_part }} <text class="tag">{{ statusLabel(group.key, item.status) }}</text></view>
        <view class="muted mt-16">提交 {{ formatDateTime(item.submitted_at || item.created_at) }}</view>
        <view v-if="item.decided_at" class="muted">处理 {{ formatDateTime(item.decided_at) }}</view>
        <view v-if="item.status === 'REJECTED' && item.reject_reason">驳回原因：{{ item.reject_reason }}</view>
      </view>
    </view>
  </view>
</template>
<script setup>
import { ref, watch } from 'vue'
import { api } from '@/utils/api'
import { formatDateTime, statusLabel } from '@/utils/labels'
const props = defineProps({ units:Array, onlyResident:Boolean })
const error = ref(false)
const groups = ref(null)
async function load() {
  error.value = false
  try {
    const [applications, appeals] = await Promise.all([api.myResidentApplications(), props.onlyResident ? null : api.myAppeals()])
    groups.value = [
      ...(appeals ? [{ key:'appeal', title:'产权证明审核', empty:'暂无申诉', rows:appeals.results || appeals }] : []),
      { key:'application', title:'同住申请', empty:'暂无同住人申请', rows:applications.results || applications }
    ]
  } catch { error.value = true }
}
watch(() => props.units, load, { immediate:true })
</script>
