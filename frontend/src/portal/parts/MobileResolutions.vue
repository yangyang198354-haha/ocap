<template>
  <div class="activity-mobile">
    <nav v-if="auth.isCommittee || meta.has_mine" class="act-segments" aria-label="议事分区">
      <router-link to="/resolutions" :aria-pressed="scope==='public'">议事记录</router-link>
      <router-link v-if="auth.isCommittee" to="/resolutions/todo" :aria-pressed="scope==='todo'">待我处理{{ meta.todo_count?' '+meta.todo_count:'' }}</router-link>
      <router-link v-if="auth.isChairOrVice || meta.has_mine" to="/resolutions/mine" :aria-pressed="scope==='mine'">我发起的</router-link>
    </nav>
    <button v-if="auth.isChairOrVice && scope==='mine'" class="act-primary" @click="$emit('create')">＋ 发起决议</button>
    <form class="act-line" @submit.prevent="update({q:input.trim()})">
      <el-input v-model="input" type="search" clearable maxlength="80" placeholder="搜索议题标题、正文" @clear="update({q:''})" />
      <button class="act-link">搜索</button>
    </form>
    <div class="act-line sources">
      <template v-if="scope==='public'">
        <button v-for="(label,key) in sources" :key="key" :aria-pressed="source===key" @click="update({source:key})">{{ label }}</button>
      </template>
      <small v-else>共 {{ total }} 项</small>
      <button class="act-link" @click="filters={status,year}; filtering=true">筛选</button>
    </div>
    <div v-if="q || status || year" class="chips">
      <button v-if="q" @click="update({q:''})">{{ q.slice(0,12) }} ×</button>
      <button v-if="status" @click="update({status:''})">{{ statuses[status] }} ×</button>
      <button v-if="year" @click="update({year:''})">{{ year }} ×</button>
      <button @click="reset">清空</button>
    </div>
    <template v-for="group in groups" :key="group.name">
      <div v-if="group.name" class="act-line"><strong>{{ group.name }} {{ group.count }}</strong><small v-if="group.name==='历史记录'">按结束时间倒序</small></div>
      <article v-for="r in group.rows" :key="(r.source||'COMMITTEE')+r.id" class="act-card">
        <div class="act-line"><small>{{ rep(r)?'业主代表表决':'业委会议题' }}</small><b class="act-tag">{{ state(r) }}</b></div>
        <h2><router-link class="decision-title" :to="rep(r)?'/polls/'+r.id+'?kind=REP_VOTE':'/resolutions/'+r.id">{{ r.title }}</router-link></h2>
        <small v-if="rep(r)">{{ r.response_count }} 份有效表决记录</small>
        <small v-else-if="!collective(r)">指定负责人审批</small>
        <small v-else-if="r.status==='WITHDRAWN'">可修改后重新提交</small>
        <DecisionParticipation v-else-if="pending(r) && r.participation" :key="r.revision" :row="r" />
        <small v-else-if="r.vote_counts">同意 {{ r.vote_counts.agree }}　反对 {{ r.vote_counts.disagree }}　弃权 {{ r.vote_counts.abstain }}</small>
        <div class="act-line">
          <small v-if="pending(r) && collective(r)">{{ remainingText(r.vote_deadline,now) }} · {{ formatDateTime(r.vote_deadline) }} 截止</small>
          <small v-else>{{ formatDateTime(r.sort_at || r.decided_at || r.created_at).slice(0,10) }}</small>
          <strong>{{ rep(r)?'查看表决结果':pending(r) && auth.isCommittee && r.can_handle && !expired(r)?(collective(r)?'去表决':'去审批'):'查看详情' }} ›</strong>
        </div>
      </article>
    </template>
    <button v-if="error" class="act-link" @click="load(!!rows.length)">{{ error }} · 重试</button>
    <p v-else-if="loading" role="status">正在加载议事记录…</p>
    <div v-else-if="!rows.length" class="act-end">
      <template v-if="source || q || status || year">没有符合条件的议事记录 <button class="act-link" @click="reset">清除筛选</button></template>
      <template v-else>{{ scope==='todo'?'暂无待处理议题':'暂无议事记录' }}</template>
    </div>
    <button v-else-if="rows.length<total" class="act-link" @click="load(true)">加载更多 · {{ rows.length }} / {{ total }}</button>
    <small v-else class="act-end">已显示全部，共 {{ total }} 条</small>
    <InfoSheet v-if="filtering" title="筛选议事记录" @dismiss="filtering=false">
      <p>议题状态</p>
      <div class="chips"><button v-for="key in available" :key="key" :aria-pressed="filters.status===key" @click="filters.status=key">{{ statuses[key] }}</button></div>
      <p>年份</p>
      <div class="chips"><button v-for="y in years" :key="y" :aria-pressed="filters.year===y" @click="filters.year=y">{{ y || '全部年份' }}</button></div>
      <p class="muted">进行中按发起时间，历史记录按结束时间筛选。</p>
      <div class="act-line"><button class="act-link" @click="filters={status:'',year:''}">重置</button>
        <button class="act-primary" @click="filtering=false;update(filters)">确定</button></div>
    </InfoSheet>
  </div>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { resolutionApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import DecisionParticipation from './DecisionParticipation.vue'
import { useActivityList, remainingText } from './useActivityList'
import InfoSheet from './InfoSheet.vue'
import './mobileActivity.css'

const props = defineProps({scope:String})
defineEmits(['create'])
const route = useRoute(), router = useRouter(), auth = useAuthStore()
const sources = { '':'全部', COMMITTEE:'业委会议题', REPRESENTATIVE:'业主代表表决' }
const statuses = { '':'全部状态', PENDING:'进行中', APPROVED:'已通过', REJECTED:'未通过', WITHDRAWN:'已撤回', CLOSED:'已结束' }
const available = computed(() => props.scope==='todo'?['','PENDING']:['','PENDING','APPROVED','REJECTED',props.scope==='mine'?'WITHDRAWN':'CLOSED'])
const status = computed(() => available.value.includes(route.query.status)?route.query.status:'')
const year = computed(() => /^\d{4}$/.test(route.query.year)?String(route.query.year):'')
const source = computed(() => props.scope==='public' && Object.hasOwn(sources,route.query.source)?route.query.source:'')
const q = computed(() => String(route.query.q || '').slice(0,80))
const input = ref(q.value), filtering = ref(false), filters = ref({})
watch(q, value => { input.value=value })
function update(values) {
  const query = {...route.query,...values}
  for (const key of Object.keys(query)) if (!query[key]) delete query[key]
  router.replace({query})
}
function reset() { input.value=''; update({q:'',source:'',status:'',year:''}) }
const params = computed(() => ({scope:props.scope,discovery:1,...(source.value?{source:source.value}:{}),
  ...(q.value?{q:q.value}:{}),...(year.value?{year:year.value}:{}),...(status.value?{status:status.value}:{})}))
const { rows, meta, total, loading, error, now, load } = useActivityList(params,({scope,...args}) => resolutionApi.list(scope,args))
const years = computed(() => [...new Set(['',...(meta.value.years || []).map(String),year.value])])
const rep = r => r.source==='REPRESENTATIVE'
const pending = r => r.status==='PENDING'
const collective = r => r.approval_mode==='HALF_MAJORITY'
const expired = r => collective(r) && pending(r) && (r.deadline_passed || !(Date.parse(r.vote_deadline)>now.value))
const state = r => expired(r)?'结果统计中':pending(r)?(collective(r)?'表决中':'审批中'):statuses[r.status] || '—'
const groups = computed(() => props.scope==='public' ? [
  {name:'进行中',count:meta.value.running_count,rows:rows.value.filter(pending)},
  {name:'历史记录',count:meta.value.running_count==null?'':total.value-meta.value.running_count,rows:rows.value.filter(r=>!pending(r))}
].filter(g=>g.rows.length) : [{name:'',rows:rows.value}])
defineExpose({refresh:load})
</script>
<style scoped>
.act-card { position:relative }
.decision-title { color:inherit; text-decoration:none }
.decision-title::after { content:''; position:absolute; inset:0 }
.sources button { padding:0; font-size:clamp(12px,3.55vw,15px); color:var(--muted); min-height:40px }
.sources button[aria-pressed=true] { color:var(--accent-text); border-bottom:2px solid var(--accent); font-weight:700 }
.chips { display:flex; flex-wrap:wrap; gap:8px }
.chips button { padding:8px 12px; color:var(--text); background:var(--tint); border-radius:var(--radius-btn) }
.chips button[aria-pressed=true] { background:var(--accent); color:var(--on-accent) }
</style>
