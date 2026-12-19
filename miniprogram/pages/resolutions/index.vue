<template>
  <ThemeRoot :hide-tabs="creating || filtering">
    <view class="wb resolutions">
      <ResolutionForm v-if="creating" :origin="origin" :rule="meta.rule" @cancel="finish()" @saved="finish(true)" />
      <template v-else>
        <view v-if="auth.isCommittee || meta.has_mine" class="wb-tabs res-tabs">
          <button :class="{active:scope==='public'}" @click="selectScope('public')">公开决议</button>
          <button v-if="auth.isCommittee" :class="{active:scope==='todo'}" @click="selectScope('todo')">待我处理{{ meta.todo_count ? ' '+meta.todo_count : '' }}</button>
          <button v-if="auth.isChairOrVice || meta.has_mine" :class="{active:scope==='mine'}" @click="selectScope('mine')">我发起的</button>
        </view>
        <button v-if="auth.isChairOrVice && scope==='mine'" class="wb-button main res-new" @click="start()">＋ 发起决议</button>
        <view class="res-search">
          <view class="res-lens" />
          <input v-model="input" confirm-type="search" maxlength="80" placeholder="搜索决议标题、正文" @confirm="search" />
          <text v-if="input || q" class="res-clear" @click="input='';search()">×</text>
          <text class="wb-link" role="button" @click="search">搜索</text>
        </view>
        <view class="res-sources">
          <template v-if="scope==='public'">
            <button v-for="(label,key) in sources" :key="key" :class="{active:source===key}" @click="source=key;load()">{{ label }}</button>
          </template>
          <text v-else class="wb-note">共 {{ total }} 项</text>
          <button @click="showFilter"><view class="res-funnel" />筛选</button>
        </view>
        <view v-if="q || status || year" class="wb-chips">
          <button v-if="q" class="wb-chip active" @click="input='';search()">{{ q.slice(0,12) }} ×</button>
          <button v-if="status" class="wb-chip active" @click="status='';load()">{{ statuses[status] }} ×</button>
          <button v-if="year" class="wb-chip active" @click="year='';load()">{{ year }} ×</button>
          <text class="wb-link" @click="reset">清空</text>
        </view>
        <view v-for="section in groups" :key="section.name">
          <view v-if="section.name" class="wb-pair res-section">
            <view>{{ section.name }} <text class="wb-note">{{ section.total }}</text></view><text v-if="section.name==='历史决议'" class="wb-note">按结束时间倒序</text>
          </view>
          <view v-for="row in section.rows" :key="row.key" class="wb-card res-card" :class="{running:pending(row)}">
            <view role="button" @click="open(row)">
              <view class="wb-pair">
                <view class="res-source"><view :class="representative(row)?'res-group-icon':'res-bank-icon'" />{{ representative(row)?'业主代表决议':'业委会决议' }}</view>
                <text class="wb-tag" :class="row.status">{{ state(row, now) }}</text>
              </view>
              <view class="res-title">{{ row.title }}</view>
              <view v-if="representative(row)" class="wb-note">{{ row.response_count }} 份有效表决记录</view>
              <view v-else-if="!collective(row)" class="wb-note">指定负责人审批</view>
              <view v-else-if="row.status==='WITHDRAWN'" class="wb-note">可修改后重新提交</view>
              <view v-else-if="!pending(row) && row.vote_counts" class="res-tally">
                <text>同意 {{ row.vote_counts.agree }}</text><text>反对 {{ row.vote_counts.disagree }}</text><text>弃权 {{ row.vote_counts.abstain }}</text>
              </view>
            </view>
            <Participants v-if="pending(row) && collective(row)" :row="row" />
            <view class="wb-tail" role="button" @click="open(row)">
              <text v-if="pending(row) && collective(row)" class="res-deadline">{{ deadline(row, now) }}</text>
              <text v-else class="wb-note">{{ formatDateTime(row.sort_at || row.decided_at || row.created_at).slice(0,10) }}</text>
              <text class="wb-link">{{ actionLabel(row) }} ›</text>
            </view>
          </view>
        </view>
        <view v-if="error" class="wb-empty" @click="load(!!items.length)">{{ error }} · 重试</view>
        <view v-else-if="loading" class="wb-empty">正在加载决议…</view>
        <view v-else-if="!items.length" class="wb-empty">
          {{ filtered?'没有符合条件的决议':scope==='todo'?'暂无待处理决议':'暂无决议' }}
          <view v-if="filtered" class="wb-link" @click="reset">清除筛选</view>
        </view>
        <button v-else-if="hasMore" class="wb-button" @click="load(true)">加载更多 · {{ items.length }} / {{ total }}</button>
        <view v-else class="wb-empty">已显示全部，共 {{ total }} 条</view>
      </template>
      <view v-if="filtering" class="res-veil" @click="filtering=false">
        <view class="res-sheet" role="dialog" aria-label="筛选决议" @click.stop>
          <view class="wb-pair"><text class="wb-title">筛选决议</text><button class="res-x" @click="filtering=false">×</button></view>
          <text>决议状态</text>
          <view class="wb-chips">
            <button v-for="key in available" :key="key" class="wb-chip" :class="{active:filters.status===key}" @click="filters.status=key">{{ statuses[key] }}</button>
          </view>
          <text>年份</text>
          <view class="wb-chips">
            <button v-for="y in years" :key="y" class="wb-chip" :class="{active:filters.year===y}" @click="filters.year=y">{{ y || '全部年份' }}</button>
          </view>
          <view class="wb-note">进行中按发起时间，历史决议按结束时间筛选。</view>
          <view class="wb-grid">
            <button class="wb-button" @click="filters={status:'',year:''}">重置</button>
            <button class="wb-button main" @click="apply">确定</button>
          </view>
        </view>
      </view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { computed, onUnmounted, ref } from 'vue'
import { onLoad, onShow, onHide, onReachBottom, onPullDownRefresh } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { useAuthStore } from '@/store/auth'
import { api } from '@/utils/api'
import { formatDateTime } from '@/utils/labels'
import { toast } from '@/utils/workbench'
import ResolutionForm from './ResolutionForm.vue'
import Participants from './Participants.vue'
import { pending, collective, representative, state, deadline, closed } from './presentation'

const auth = useAuthStore()
const sources = { all:'全部', COMMITTEE:'业委会决议', REPRESENTATIVE:'业主代表决议' }
const statuses = { '':'全部状态', PENDING:'进行中', APPROVED:'已通过', REJECTED:'未通过', WITHDRAWN:'已撤回', CLOSED:'已结束' }
const scope = ref('public'), source = ref('all'), status = ref(''), year = ref('')
const q = ref(''), input = ref(''), filters = ref({}), filtering = ref(false)
const creating = ref(false), origin = ref(null), meta = ref({})
const items = ref([]), total = ref(0), loading = ref(false), error = ref(''), now = ref(Date.now())
const available = computed(() => scope.value==='todo' ? ['', 'PENDING'] : ['', 'PENDING', 'APPROVED', 'REJECTED', scope.value==='mine'?'WITHDRAWN':'CLOSED'])
const years = computed(() => ['', ...new Set([...(meta.value.years || []), ...(year.value?[year.value]:[])])])
const filtered = computed(() => q.value || status.value || year.value || source.value!=='all')
const hasMore = computed(() => items.value.length < total.value)
const groups = computed(() => scope.value==='public' ? [
  { name:'进行中', total:meta.value.running_count, rows:items.value.filter(pending) },
  { name:'历史决议', total:meta.value.running_count==null?'':total.value-meta.value.running_count, rows:items.value.filter(r=>!pending(r)) }
].filter(g=>g.rows.length) : [{ name:'', rows:items.value }])

function actionLabel(row) {
  if (representative(row)) return '查看表决结果'
  if (row.can_handle && !closed(row,now.value)) return collective(row)?'去表决':'去审批'
  return '查看详情'
}
function open(row) {
  uni.navigateTo({ url: (representative(row)?'/pages/polls/detail?id=':'/pages/resolutions/detail?id=')+row.id })
}
let seq=0, page=0, timer
async function load(append=false, refresh=false) {
  if (append && (loading.value || !hasMore.value)) return
  const current=++seq, target=append?page+1:1
  loading.value=true
  error.value=''
  if (!append && !refresh) { items.value=[]; total.value=0 }
  try {
    // 返回列表时保留已读页。接口单次最多 100 条，超过后按批更新。
    const size=refresh ? Math.min(100, Math.max(1,page)*20) : 20
    const activeScope=scope.value
    const params={
      discovery:1, page_size:size,
      ...(source.value!=='all'?{source:source.value}:{}), ...(q.value?{q:q.value}:{}),
      ...(status.value?{status:status.value}:{}), ...(year.value?{year:year.value}:{})
    }
    const data=await api.resolutions(activeScope, {...params, page:target})
    if (current!==seq) return
    const results=[...(data.results || [])]
    if (refresh) {
      const limit=Math.min(page*20, data.count)
      for (let offset=size; offset<limit; offset+=size) {
        const next=await api.resolutions(activeScope,{...params, page:offset/size+1})
        if (current!==seq) return
        results.push(...next.results.slice(0,limit-offset))
      }
    }
    const rows=results.map(r=>({...r,key:(r.source || 'COMMITTEE')+r.id}))
    const merged=append?[...items.value,...rows]:rows
    items.value=Array.from(new Map(merged.map(r=>[r.key,r])).values())
    total.value=rows.length?(data.count ?? items.value.length):items.value.length
    const { todo_count, running_count, years, has_mine, rule }=data
    meta.value={ todo_count, running_count, years, has_mine, rule }
    page=refresh ? Math.max(1,Math.ceil(rows.length/20)) : target
  } catch (e) {
    if (current===seq) error.value=e.message || '加载失败'
  } finally { if (current===seq) loading.value=false }
}
function showFilter() { filters.value={status:status.value,year:year.value}; filtering.value=true }
function apply() { filtering.value=false;status.value=filters.value.status;year.value=filters.value.year;return load() }
function search() { q.value=input.value.trim();return load() }
function reset() { input.value=q.value=year.value=status.value='';source.value='all';return load() }
function selectScope(key) { scope.value=key;return reset() }
function start(row=null) {
  if (!auth.isChairOrVice) return
  origin.value=row
  creating.value=true
  uni.setNavigationBarTitle({title:'发起决议'})
  uni.pageScrollTo?.({scrollTop:0,duration:0})
}
function finish(saved=false) {
  creating.value=false
  origin.value=null
  uni.setNavigationBarTitle({title:'公开决议'})
  if (saved) return selectScope('mine')
}
let initial={}
onLoad(query=>{initial=query || {}})
onShow(async()=>{
  now.value=Date.now()
  clearInterval(timer)
  timer=setInterval(()=>{now.value=Date.now()},30000)
  if (creating.value) return
  await auth.fetchMe().catch(()=>null)
  if (initial.scope==='mine' || initial.scope==='todo' && auth.isCommittee) scope.value=initial.scope
  const from=initial.origin
  initial={}
  await load(false,true)
  if (from && auth.isChairOrVice) {
    try {
      const r=await api.resolution(from)
      if (r.initiator?.id===auth.me?.profile?.id && r.status==='REJECTED' && !r.reopened_by_id) start(r)
    } catch (e) { toast(e.message) }
  }
})
onHide(()=>clearInterval(timer))
onUnmounted(()=>clearInterval(timer))
onReachBottom(()=>{if(!creating.value && !filtering.value)return load(true)})
onPullDownRefresh(async()=>{ try { if(!creating.value) await load() } finally { uni.stopPullDownRefresh() } })
</script>
