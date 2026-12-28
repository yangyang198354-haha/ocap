<template>
  <ThemeRoot>
    <view class="wb">
      <PollForm v-if="creating && auth.isChairOrVice" :kind="kind" @cancel="closeEditor" @saved="created" />
      <template v-else>
        <view class="wb-tabs">
          <button :class="{active:!rep}" @click="switchKind('SURVEY')">意见收集</button>
          <button :class="{active:rep}" @click="switchKind('REP_VOTE')">业主代表表决</button>
        </view>
        <view class="wb-hero finance-hero">
          <view class="finance-banner">
            <image class="finance-scene" :src="'/static/me/' + theme.current + '.jpg'" mode="widthFix" aria-hidden="true" />
            <view class="finance-shade" aria-hidden="true" />
            <image class="finance-art" mode="aspectFit" aria-hidden="true"
              :src="'/static/dashboard/' + theme.current + (rep ? '-vote.svg' : '-survey.svg')" />
            <view class="wb-note">{{ rep ? '代表议事' : '红枫岭 · 社区调查' }}</view>
            <view class="ui-heading">{{ rep ? '参与小区事务表决' : '听听你的想法' }}</view>
            <view class="wb-note">{{ rep ? '仅受邀业主代表可参与。' : '每个专有部分限交一份。' }}</view>
            <view class="wb-note">截止后统一公开汇总结果。</view>
          </view>
        </view>
        <view class="ui-between ui-section">
        <view class="ui-segments poll-filters ui-grow">
          <button :class="{active:!closed}" @click="selectStatus(false)">进行中{{ !closed && meta.pending ? ' · '+meta.pending+(rep?' 待表决':' 待填') : '' }}</button>
          <button :class="{active:closed}" @click="selectStatus(true)">已结束</button>
        </view>
        <button v-if="auth.isChairOrVice" class="wb-button small" @click="edit">{{ rep ? '发起表决' : '发起征集' }}</button>
        </view>
        <view v-for="item in items" :key="item.id" class="wb-card poll-item" @click="open(item)">
          <view class="ui-between">
            <text class="wb-tag" :class="item.status==='OPEN' && item.can_respond ? 'PENDING' : item.responded ? 'APPROVED' : ''">{{ state(item) }}</text>
            <text class="wb-note">{{ item.question_count }} 道题 · 约 {{ Math.max(1,Math.ceil(item.question_count/3)) }} 分钟</text>
          </view>
          <view class="wb-title subject">{{ item.title }}</view>
          <view class="ui-between wb-note">
            <text>{{ scopeLabel(item) }}</text>
            <text v-if="!closed && item.can_respond" class="due-time">{{ remaining(item.deadline) }}</text>
          </view>
          <view class="ui-between">
            <text class="wb-note">{{ formatDateTime(item.deadline) }} {{ closed ? '结束' : '截止' }}</text>
            <view class="ui-inline">{{ closed ? '查看结果' : item.can_respond ? (rep?'去表决':'去填写') : '查看详情' }} ›</view>
          </view>
        </view>
        <UiState v-if="loading || error || !items.length" :loading="loading" :error="error"
          :message="closed ? '暂无已结束的记录' : rep ? '暂无进行中的代表表决' : '暂无进行中的意见收集'"
          :action="closed ? '' : '查看历史'" @retry="error ? retry() : selectStatus(true)" />
        <button v-else-if="more" class="wb-button small" @click="next">加载更多</button>
        <view v-else class="ui-state">已显示全部 · 共 {{ total }} 项</view>
      </template>
    </view>
  </ThemeRoot>
</template>
<script setup>
import { computed,ref,onUnmounted } from 'vue'
import { onLoad,onShow,onHide,onReachBottom,onPullDownRefresh } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import UiState from '@/components/UiState.vue'
import { api } from '@/utils/api'
import { formatDateTime } from '@/utils/labels'
import { useMobileList } from '@/utils/mobileList'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { scopeLabel } from './pollPresentation'
import PollForm from './PollForm.vue'

const auth=useAuthStore(),theme=useThemeStore()
const creating=ref(false),closed=ref(false),kind=ref('SURVEY')
const rep=computed(()=>kind.value==='REP_VOTE')
const {items,total,loading,error,more,meta,reset,next,retry}=useMobileList(params => api.polls({
  ...params, mobile:1, status:closed.value?'CLOSED':'OPEN', kind:kind.value
}))
const state=item=>closed.value?'已结束':item.can_respond?(rep.value?'待表决':'待填写'):item.responded?'已提交':'仅查看'
function switchKind(k) { if (kind.value!==k) { kind.value=k; closed.value=false; reset() } }
function selectStatus(value) { if (closed.value!==value) { closed.value=value; reset() } }
function open(item) {
  uni.navigateTo({url:'/pages/polls/detail?id='+item.id,events:{ submitted:(pending)=>{
    if (pending) { item.responded=true; return }
    if (item.can_respond && meta.value.pending>0) meta.value.pending--
    item.responded=true
    item.can_respond=false
  } }})
}
const now=ref(Date.now())
let timer
function remaining(date) {
  const mins=Math.ceil((Date.parse(date)-now.value)/60000)
  if (!Number.isFinite(mins)) return ''
  if (mins<=0) return '已截止'
  if (mins>=1440) return '剩余 '+Math.floor(mins/1440)+' 天'
  if (mins>=60) return '剩余 '+Math.floor(mins/60)+' 小时'
  return '剩余 '+mins+' 分钟'
}
function tick() {
  const before=now.value
  now.value=Date.now()
  if (!creating.value && !closed.value && items.value.some(r=>Date.parse(r.deadline)>before && Date.parse(r.deadline)<=now.value)) reset()
}
let position=0
function edit() {
  uni.createSelectorQuery?.().selectViewport().scrollOffset(r=>{position=r?.scrollTop||0}).exec()
  creating.value=true
  uni.pageScrollTo?.({scrollTop:0,duration:0})
}
function closeEditor() { creating.value=false; uni.pageScrollTo?.({scrollTop:position,duration:0}) }
function created() { creating.value=false; closed.value=false; uni.pageScrollTo?.({scrollTop:0,duration:0}); reset() }
onLoad(options=>{
  closed.value=options?.status==='CLOSED'
  if (options?.kind==='REP_VOTE') kind.value='REP_VOTE'
  creating.value=options?.create==='1'
  return reset()
})
onShow(async()=>{
  tick()
  clearInterval(timer)
  timer=setInterval(tick,60000)
  await auth.fetchMe().catch(()=>null)
  if (!auth.isChairOrVice) creating.value=false
})
onHide(()=>clearInterval(timer))
onUnmounted(()=>clearInterval(timer))
onReachBottom(()=>{ if (!creating.value && !error.value) next() })
onPullDownRefresh(async()=>{ try { if (!creating.value) await reset() } finally { uni.stopPullDownRefresh() } })
</script>
<style scoped>
.finance-banner .ui-heading {font-size:clamp(16px,5vw,21px);margin:5px 0}
@media(max-width:390px){
  .finance-banner {--ui-note:12px;padding-right:24%}
}
.poll-filters {margin:0}
.due-time {color:var(--accent)}
.subject {margin:12px 0 5px}
</style>
