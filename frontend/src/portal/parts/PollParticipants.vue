<template>
  <section class="card">
    <button class="toggle" :aria-expanded="expanded" @click="toggle">
      <strong>{{ survey ? '参与的专有部分' : '参与人员名单' }}
        <small v-if="rows || (!survey && count!=null)">{{ rows?.length ?? count }} {{ survey?'户':'人' }}</small>
      </strong>
      <span>{{ expanded ? '收起 ↑' : '展开 ↓' }}</span>
    </button>
    <template v-if="expanded">
      <p v-if="loading" role="status">正在加载名单…</p>
      <p v-else-if="failed" role="alert">加载失败 <el-button @click="load">重试</el-button></p>
      <template v-else-if="survey">
        <p class="muted">仅公开参与的专有部分，不公开提交人和具体意见。</p>
        <p v-if="count>rows.length" class="muted">部分历史反馈无法确认专有部分，未计入名单。</p>
        <div class="buildings">
          <button v-for="b in buildings" :key="b" :aria-pressed="selected===b" @click="selected=b">
            {{ !b ? '全部' : buildingLabel(b) }}
          </button>
        </div>
        <p>共 {{ filtered.length }} 个专有部分</p>
        <div class="group-list">
          <div v-for="group in groups" :key="group.label">
            <strong>{{ group.label }}</strong> · {{ group.rows.length }} 户
            <ul class="units"><li v-for="(u,i) in group.rows" :key="i">{{ u.specific_part }}</li></ul>
          </div>
        </div>
      </template>
      <ParticipantList v-else :items="rows" />
    </template>
  </section>
</template>
<script setup>
import { computed, ref } from 'vue'
import { pollApi } from '@/shared/api'
import ParticipantList from './ParticipantList.vue'
const props = defineProps({ poll:Object, count:Number })
const survey = computed(() => props.poll.kind==='SURVEY')
const expanded=ref(false), loading=ref(false), failed=ref(false)
const rows=ref(null), selected=ref('')
const buildings=computed(() => ['', ...new Set((rows.value || []).map(u=>u.building).filter(Boolean))])
const filtered=computed(() => (rows.value || []).filter(u=>!selected.value || u.building===selected.value))
const buildingLabel=b=>/^\d+$/.test(b) ? b+'栋' : b || '其他'
const groups=computed(()=>{
  const byBuilding=new Map()
  for (const unit of filtered.value) {
    const key=unit.building
    if (!byBuilding.has(key)) byBuilding.set(key,{label:buildingLabel(key),rows:[]})
    byBuilding.get(key).rows.push(unit)
  }
  return Array.from(byBuilding.values())
})
function toggle() {
  expanded.value=!expanded.value
  if (expanded.value && !rows.value && !loading.value) load()
}
async function load() {
  loading.value=true
  failed.value=false
  try { rows.value=(await pollApi.participants(props.poll.id)).results }
  catch { failed.value=true }
  finally { loading.value=false }
}
</script>
<style scoped>
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.toggle{display:flex;width:100%;justify-content:space-between;font-weight:650;padding:6px 0}
.toggle span{color:var(--accent-text,var(--accent))}
.buildings{display:flex;gap:8px;flex-wrap:wrap}
.buildings button,.units li{padding:8px 14px;border:1px solid var(--line);border-radius:var(--radius-md)}
.buildings button[aria-pressed=true]{border-color:var(--accent);background:var(--tint)}
.group-list{max-height:480px;overflow:auto}
.units{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;list-style:none;padding:0}
.units li{text-align:center;overflow-wrap:anywhere}
</style>
