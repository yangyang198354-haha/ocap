<template>
  <view class="wb-card">
    <view class="wb-pair" role="button" :aria-expanded="expanded" @click="toggle">
      <text class="wb-title">参与的专有部分</text>
      <text class="wb-link">{{ expanded?'收起 ⌃':'展开 ﹀' }}</text>
    </view>
    <template v-if="expanded">
      <view v-if="loading" class="wb-note">正在加载名单…</view>
      <button v-else-if="failed" class="wb-button small" @click="load">加载失败，点击重试</button>
      <template v-else>
        <view class="wb-note">仅公开参与的专有部分，不公开提交人和具体意见。</view>
        <view v-if="count>rows.length" class="wb-note">部分历史反馈无法确认专有部分，未计入名单。</view>
        <view class="building-filter">
          <button v-for="(b,i) in buildings" :key="i" class="wb-button small" :class="{main:b.value===selected}"
            @click="select(b.value)">{{ b.label }}</button>
        </view>
        <view class="wb-note">共 {{ filtered.length }} 个专有部分</view>
        <view v-for="group in groups" :key="group.label">
          <view class="wb-pair"><text>{{ group.label }}</text><text class="wb-note">{{ group.count }} 户</text></view>
          <view class="unit-grid">
            <view v-for="(u,i) in group.rows" :key="i" class="unit-cell">{{ u.specific_part }}</view>
          </view>
        </view>
        <button v-if="limit<filtered.length" class="wb-button small" @click="limit+=60">加载更多</button>
      </template>
    </template>
  </view>
</template>
<script setup>
import { computed,ref } from 'vue'
import { api } from '@/utils/api'
const props=defineProps({ pollId:[Number,String], count:Number })
const expanded=ref(false),loading=ref(false),failed=ref(false),rows=ref(null)
const selected=ref(''),limit=ref(60)
const buildingLabel=value=>/^\d+$/.test(value)?value+'栋':value || '其他'
const buildings=computed(()=>{
  const values=new Set((rows.value || []).map(u=>u.building).filter(Boolean))
  return [{value:'',label:'全部'}, ...Array.from(values,value=>({value,label:buildingLabel(value)}))]
})
const filtered=computed(()=>(rows.value || []).filter(u=>!selected.value || u.building===selected.value))
const groups=computed(()=>{
  const byBuilding=new Map()
  filtered.value.forEach((unit,index)=>{
    const value=unit.building
    if (!byBuilding.has(value)) byBuilding.set(value,{label:buildingLabel(value),count:0,rows:[]})
    const group=byBuilding.get(value)
    group.count++
    if (index<limit.value) group.rows.push(unit)
  })
  return Array.from(byBuilding.values()).filter(g=>g.rows.length)
})
function select(value) {
  selected.value=value
  limit.value=60
}
function toggle() {
  expanded.value=!expanded.value
  if (expanded.value && !rows.value && !loading.value) load()
}
async function load() {
  loading.value=true
  failed.value=false
  try { rows.value=(await api.pollParticipants(props.pollId)).results }
  catch { failed.value=true }
  finally { loading.value=false }
}
</script>
<style scoped>
.building-filter{display:flex;flex-wrap:wrap;gap:12rpx;margin:18rpx 0}
.building-filter .wb-button{margin:0;flex:none;width:auto}
.unit-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12rpx;margin:16rpx 0}
.unit-cell{background:var(--bg);border-radius:var(--radius-md);padding:16rpx 6rpx;text-align:center;word-break:break-all;font-size:26rpx}
</style>
