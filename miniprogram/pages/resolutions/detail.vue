<template>
  <ThemeRoot hide-tabs>
    <view class="wb resolutions wb-form">
      <ResolutionForm v-if="editing" :withdrawn="item" @cancel="endEdit" @saved="resubmitted" />
      <view v-else-if="error" class="wb-empty" @click="load">{{ error }} · 点击重试</view>
      <view v-else-if="!item" class="wb-empty">正在加载议事记录…</view>
      <template v-else>
        <ActivityHeader source="业委会议题" :status="item.status" :label="state(item,now)"
          :number="recordNo(item.id)+(item.origin_id?' · 重新发起':'')" :title="item.title"
          :creator="item.initiator?.display_name" :start="item.submitted_at || item.created_at" :deadline="item.vote_deadline" />
        <button v-if="isInitiator && pending(item) && !expired" class="res-toggle" :disabled="busy" @click="withdraw">撤回决议</button>
        <view v-if="item.origin_id || item.reopened_by_id" class="wb-card">
          <template v-if="item.origin_id">
            <view class="res-subtitle">重新发起说明</view>
            <view class="res-prose">{{ item.reissue_reason || '原决议未通过，本次重新发起并独立表决。' }}</view>
            <view class="wb-pair wb-link" @click="related(item.origin_id)">
              <text>查看原决议 · {{ recordNo(item.origin_id) }}</text><text class="wb-tag REJECTED">未通过 ›</text>
            </view>
          </template>
          <view v-if="item.reopened_by_id" class="wb-pair wb-link" @click="related(item.reopened_by_id)">
            <text>查看重新发起的决议 · {{ recordNo(item.reopened_by_id) }}</text>
            <text class="wb-tag" :class="item.reopened_by_status">{{ nextState }} ›</text>
          </view>
        </view>
        <ActivityContent title="决议正文" :text="item.content" :files="item.attachments" />
        <view v-if="item.status==='WITHDRAWN'" class="wb-card wb-note">本轮决议已撤回，重新提交后将开启新一轮审批。</view>
        <view v-else-if="collective(item)" class="wb-card">
          <view class="wb-pair"><text class="wb-title">{{ pending(item)?'表决进度':'表决结果' }}</text><text class="wb-link" @click="rule=!rule">表决规则 {{ rule?'⌃':'﹀' }}</text></view>
          <view class="res-counts">
            <view><text>{{ share.agree }}</text>同意</view>
            <view><text>{{ share.disagree }}</text>反对</view>
            <view><text>{{ share.abstain }}</text>弃权</view>
          </view>
          <view class="vote-bar">
            <view class="vote-agree" :style="{width:share.agreePct+'%'}" />
            <view class="vote-disagree" :style="{width:share.disagreePct+'%'}" />
            <view class="vote-abstain" :style="{width:share.abstainPct+'%'}" />
          </view>
          <Participants :row="item" detail />
          <view v-if="rule" class="res-rule">{{ ruleText(item.rule) }}{{ pending(item)?'截止后统一统计，以结算时的基数为准。':'' }}</view>
          <view v-if="item.vote_deadline" class="wb-note">{{ expired?'已截止，结果统计中':'表决截止' }} · {{ formatDateTime(item.vote_deadline) }}</view>
        </view>
        <view v-else class="wb-card wb-pair"><text class="wb-title">指定负责人审批</text><text class="wb-note">{{ state(item,now) }}</text></view>
        <view class="wb-card">
          <view class="res-subtitle">议事过程</view>
          <view class="wb-step APPROVED">
            {{ item.revision > 1 ? '重新提交 · 第 '+item.revision+' 轮' : '发起决议' }}
            <view class="wb-note">{{ formatDateTime(item.submitted_at || item.created_at) }} · {{ item.initiator?.display_name }}</view>
          </view>
          <view class="wb-step" :class="pending(item)?'ACTIVE':'APPROVED'">
            {{ collective(item)?'委员集体表决':'指定负责人审批' }}
            <view v-if="item.participation" class="wb-note">{{ item.participation.voted }} 人参与</view>
          </view>
          <view class="wb-step" :class="item.status">{{ pending(item) && !expired ? (collective(item)?'等待表决截止':'等待审批') : state(item,now) }}
            <view v-if="item.decided_at" class="wb-note">{{ formatDateTime(item.decided_at) }}</view>
          </view>
          <view v-if="item.approval_instance_id" class="wb-link" @click="openApproval(true)">查看审批过程 ›</view>
        </view>
        <view class="wb-empty">决议记录编号 · {{ recordNo(item.id) }}</view>
        <view v-if="canVote" class="wb-dock">
          <button v-for="c in choices" :key="c.id" class="wb-button" :class="c.style" :disabled="busy" @click="choice=c">{{ c.label }}</button>
        </view>
        <view v-else-if="item.has_voted && pending(item) && !expired" class="wb-dock res-completed">✓ 您已完成本轮表决</view>
        <view v-else-if="item.can_decide && item.approval_instance_id" class="wb-dock"><button class="wb-button main" @click="openApproval(false)">去审批并签字</button></view>
        <view v-else-if="isInitiator && item.status==='WITHDRAWN'" class="wb-dock"><button class="wb-button main" @click="edit">修改后重新提交</button></view>
        <view v-else-if="auth.isChairOrVice && isInitiator && item.status==='REJECTED' && !item.reopened_by_id" class="wb-dock"><button class="wb-button main" @click="reissue">重新发起决议</button></view>
        <view v-if="choice" class="res-veil" @click="cancelVote">
          <view class="res-sheet" role="dialog" aria-label="确认提交表决" @click.stop>
            <view class="wb-title">确认提交表决</view>
            <view class="res-prose">{{ item.title }}</view>
            <view class="res-choice" :class="choice.style">{{ choice.label }}</view>
            <view class="wb-note">本轮提交后将无法修改。</view>
            <view class="wb-grid">
              <button class="wb-button" :disabled="busy" @click="cancelVote">返回修改</button>
              <button class="wb-button main" :disabled="busy || !canVote" @click="vote">{{ expired?'已截止':'确认提交' }}</button>
            </view>
          </view>
        </view>
      </template>
    </view>
  </ThemeRoot>
</template>
<script setup>
import { computed, ref, onUnmounted } from 'vue'
import { onShareAppMessage, onShareTimeline, onLoad, onShow, onHide } from '@dcloudio/uni-app'
import { usePageShare } from '@/utils/usePageShare'
import { validShareId } from '@/utils/share'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ActivityHeader from '@/components/ActivityHeader.vue'
import ActivityContent from '@/components/ActivityContent.vue'
import ResolutionForm from './ResolutionForm.vue'
import Participants from './Participants.vue'
import { pending, collective, closed, state, ruleText, recordNo } from './presentation'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { formatDateTime } from '@/utils/labels'
import { toast } from '@/utils/workbench'
import { voteShare } from '@/utils/voteShare'

const choices = [
  {id:'AGREE',label:'同意',style:'main'}, {id:'DISAGREE',label:'反对',style:'danger'}, {id:'ABSTAIN',label:'弃权',style:'neutral'}
]
const auth=useAuthStore(), item=ref(null), choice=ref(null), rule=ref(false)
const editing=ref(false), busy=ref(false), error=ref(''), now=ref(Date.now())
const share=computed(()=>voteShare(item.value?.vote_counts))
const expired=computed(()=>closed(item.value,now.value))
const isInitiator=computed(()=>!!item.value?.initiator?.id && item.value.initiator.id===auth.me?.profile?.id)
const canVote=computed(()=>pending(item.value) && collective(item.value) && item.value.can_vote===true && auth.isCommittee && !expired.value)
const refreshing = ref(false)
const sharePage = usePageShare('resolutions', () => editing.value || error.value || refreshing.value ? null : item.value)
onShareAppMessage(sharePage.message)
onShareTimeline(sharePage.timeline)

let id, version=0, timer
function clearTimer() { clearTimeout(timer) }
function schedule() {
  clearTimer()
  now.value=Date.now()
  const left=Date.parse(item.value?.vote_deadline)-now.value
  if (pending(item.value) && left>0) timer=setTimeout(schedule,Math.min(left,2147483647))
}
async function load() {
  if (!validShareId(id)) { error.value='无效的决议编号'; return }
  refreshing.value=true
  const seq=++version
  error.value=''
  try {
    const data=await api.resolution(id,{discovery:1})
    if (version!==seq) return
    if (item.value?.revision!==data.revision || !data.can_vote) choice.value=null
    item.value=data
    schedule()
  } catch (e) { if(seq===version)error.value=e.message || '加载失败' }
  finally { if(seq===version)refreshing.value=false }
}
const nextState=computed(()=>{
  const status=item.value?.reopened_by_status
  return status==='PENDING' ? '进行中' : state({status},now.value)
})
function related(target) {
  const pages=typeof getCurrentPages==='function' ? getCurrentPages() : []
  const prev=pages[pages.length-2]
  if (prev?.route==='pages/resolutions/detail' && Number(prev.options?.id)===target) return uni.navigateBack()
  uni.navigateTo({url:'/pages/resolutions/detail?id='+target})
}
function openApproval(readonly) {
  uni.navigateTo({url:'/pages/approvals/detail?id='+item.value.approval_instance_id+(readonly?'&readonly=1':'')})
}
function edit() {
  editing.value=true
  uni.setNavigationBarTitle({title:'重新提交决议'})
  uni.pageScrollTo?.({scrollTop:0,duration:0})
}
function endEdit() { editing.value=false;uni.setNavigationBarTitle({title:'议题详情'}) }
function resubmitted() { endEdit();return load() }
function reissue() { uni.navigateTo({url:'/pages/resolutions/index?origin='+id}) }
function withdraw() {
  uni.showModal({title:'撤回决议？',content:'撤回后可在“我发起的”修改并重新提交。',confirmText:'确认撤回',
    success:async res=>{
      if(!res.confirm || busy.value)return
      busy.value=true
      try { await api.withdrawResolution(id);toast('已撤回') }
      catch(e){toast(e.message)}
      finally { await load();busy.value=false }
    }})
}
function cancelVote() { if(!busy.value)choice.value=null }
async function vote() {
  if(busy.value || !choice.value)return
  now.value=Date.now()
  if(!canVote.value){choice.value=null;return toast('表决已截止或不可参与')}
  busy.value=true
  try {
    await api.vote(id,choice.value.id,item.value.revision)
    item.value={...item.value,can_vote:false,has_voted:true}
    toast('表决已提交')
  } catch(e){toast(e.message)}
  finally {choice.value=null;await load();busy.value=false}
}
onLoad(query=>{id=query.id})
onShow(async()=>{
  if(editing.value || busy.value)return
  await Promise.all([auth.fetchMe().catch(()=>null),load()])
})
onHide(clearTimer)
onUnmounted(clearTimer)
</script>
