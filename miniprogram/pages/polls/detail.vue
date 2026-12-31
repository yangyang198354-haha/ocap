<template>
  <ThemeRoot>
    <UiState v-if="loading || failure" :loading="loading" :error="failure" @retry="load" />
    <template v-else-if="poll">
    <view class="wb" :class="{'ui-safe':canAnswer}">
      <ActivityHeader :source="rep?'业主代表表决':'意见收集'" :status="poll.status" :label="poll.status==='CLOSED'?'已结束':'进行中'"
        :title="poll.title" :creator="poll.creator_name" :start="poll.created_at" :deadline="poll.deadline" />
      <ActivityContent :title="rep?'表决事项':'征集说明'" :text="matter" :files="poll.attachments" />
      <RepresentativeResult v-if="poll.status==='CLOSED'" :poll="poll" :result="result" @retry="loadResult" />
      <view v-else class="wb-card resolutions">
        <view class="res-subtitle">参与人员名单</view>
        <Participants :key="String(submitted)" :row="poll" poll detail />
      </view>
      <view v-if="poll.status==='OPEN'" class="wb-card">
        <view class="wb-note">{{ scopeLabel(poll) }} · {{ poll.questions.length }} 道题</view>
        <view v-if="unit" class="ui-help">每个专有部分限交一份。参与名单展示头像，仅本人可查看自己的答案。</view>
        <view v-else-if="submitted || poll.my_response" class="ui-label">你已提交，本次回答无法修改。截止后可查看汇总结果。</view>
        <view v-else-if="!poll.can_respond" class="ui-help">你不在本次参与范围内，截止后可查看汇总结果。</view>
        <view v-else class="ui-help">每人仅可提交一次，截止前不展示汇总结果。</view>
      </view>
      <view v-if="unit" class="wb-card">
        <view class="wb-note">本户反馈 · 专有部分</view>
        <picker v-if="poll.units.length>1" :range="unitLabels" :value="unitIndex" :disabled="checking || sending" @change="switchUnit">
          <view class="wb-field">{{ unitLabels[unitIndex] }} ⌄</view>
        </picker>
        <view v-else class="wb-title">{{ unitLabels[unitIndex] }}</view>
        <template v-if="unit.response">
          <view class="ui-label">提交人 {{ unit.response.submitted_by }}</view>
          <view class="wb-note">{{ formatDateTime(unit.response.submitted_at) }} 提交</view>
          <view v-for="(q,i) in poll.questions" :key="q.id">
            <view class="ui-label">{{ i+1 }}. {{ q.title }}</view>
            <view style="white-space:pre-wrap;overflow-wrap:anywhere">{{ answerText(q,answers[q.id]) }}</view>
          </view>
        </template>
        <view v-else-if="unit.responded" class="ui-help">仅提交人本人可查看答案。</view>
      </view>
      <Questions v-if="poll.status==='OPEN' && !unit?.responded" :questions="poll.questions" :answers="answers" :readonly="!canAnswer" :invalid="invalid" @change="choose" />
      <view v-if="canAnswer" class="wb-dock">
        <view class="ui-grow wb-note">
          <view v-if="required.length">必答进度 {{ complete }} / {{ required.length }}</view>
          <view v-else>全部为选答题</view>
          <view v-if="required.length" class="ui-track"><view class="ui-fill" :style="{width:complete/required.length*100+'%'}" /></view>
        </view>
        <button class="wb-button main" @click="review">{{ rep ? '提交表决' : '提交答卷' }}</button>
      </view>
      <UiSheet v-if="checking" :busy="sending" title="提交前核对" @close="checking=false">
        <view v-if="unit" class="wb-title">{{ unit.specific_part }}</view>
        <view v-for="(q,i) in poll.questions" :key="q.id">
          <view class="ui-label">{{ i+1 }}. {{ q.title }}</view>
          <view class="wb-note">{{ answerText(q,answers[q.id]) }}</view>
        </view>
        <view class="ui-help">提交后无法修改，结果将在截止后统一公开。</view>
        <view v-if="issue" class="ui-error">{{ issue }}</view>
        <view class="wb-grid">
          <button class="wb-button" :disabled="sending" @click="checking=false">继续修改</button>
          <button class="wb-button main" :disabled="sending" @click="submit">{{ sending ? '提交中…' : issue ? '重新提交' : '确认提交' }}</button>
        </view>
      </UiSheet>
    </view>
    </template>
  </ThemeRoot>
</template>
<script setup>
import ActivityHeader from '@/components/ActivityHeader.vue'
import ActivityContent from '@/components/ActivityContent.vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import UiSheet from '@/components/UiSheet.vue'
import UiState from '@/components/UiState.vue'
import Participants from '../resolutions/Participants.vue'
import RepresentativeResult from '../resolutions/RepresentativeResult.vue'
import Questions from './Questions.vue'
import { scopeLabel, answerText } from './pollPresentation'
import { computed,reactive,ref } from 'vue'
import { onShareAppMessage, onShareTimeline, onLoad } from '@dcloudio/uni-app'
import { usePageShare } from '@/utils/usePageShare'
import { validShareId } from '@/utils/share'
import { api } from '@/utils/api'
import { pollDetail } from '@/utils/contentCache'
import { formatDateTime } from '@/utils/labels'
import { toast } from '@/utils/workbench'

const poll=ref(null),result=ref(null),drafts=reactive({}),id=ref('')
const loading=ref(false),failure=ref(''),sending=ref(false),issue=ref(''),invalid=ref(null),checking=ref(false),submitted=ref(false)
const sharePage = usePageShare('polls', () => loading.value || failure.value ? null : poll.value)
onShareAppMessage(sharePage.message)
onShareTimeline(sharePage.timeline)

const unitIndex=ref(0)
const unit=computed(()=>poll.value?.units?.[unitIndex.value])
const unitLabels=computed(()=>(poll.value?.units || []).map(u=>u.specific_part+(u.responded?' · 已提交':' · 未提交')))
const answers=computed(()=>drafts[unit.value?.unit_id ?? 0] || {})
function switchUnit(event) {
  if (checking.value || sending.value) return
  invalid.value=null
  unitIndex.value=Number(event.detail.value)
}
const matter=computed(()=>poll.value?.description || poll.value?.questions?.map(q=>q.title).join('\n'))
const rep=computed(()=>poll.value?.kind==='REP_VOTE')
const canAnswer=computed(()=>poll.value?.status==='OPEN' && poll.value.can_respond && !unit.value?.responded && !poll.value.my_response && !submitted.value)
const required=computed(()=>poll.value.questions.filter(q=>q.required))
const filled=v=>Array.isArray(v) ? v.length>0 : !!String(v??'').trim()
const complete=computed(()=>required.value.filter(q=>filled(answers.value[q.id])).length)
function choose(key,value) {
  if (!canAnswer.value || checking.value) return
  answers.value[key]=value
  if (invalid.value===key && filled(value)) invalid.value=null
}
async function load() {
  if (!validShareId(id.value)) { failure.value='无效的活动编号'; return }
  loading.value=true
  failure.value=''
  try {
    const data=await pollDetail(id.value)
    const selected=unit.value?.unit_id
    poll.value=data
    const units=data.units || []
    const previous=units.findIndex(u=>u.unit_id===selected)
    unitIndex.value=previous>=0 ? previous : Math.max(0,units.findIndex(u=>!u.responded))
    for (const u of units.length ? units : [{unit_id:0}]) {
      if (!u.responded && drafts[u.unit_id] && !data.my_response) continue
      const draft=drafts[u.unit_id]={}
      for (const row of u.response?.answers || data.my_response || []) {
        const q=data.questions.find(q=>q.id===row.question_id)
        draft[row.question_id]=q?.qtype==='MULTI' && typeof row.value==='string' ? row.value.split(',') : row.value
      }
    }
    submitted.value=false
    if (data.status==='CLOSED') {
      if (rep.value) uni.setNavigationBarTitle?.({title:'业主代表表决结果'})
      result.value=data.results
      if (!result.value) await loadResult()
    } else if (rep.value) uni.setNavigationBarTitle?.({title:'业主代表表决'})
  } catch (e) { failure.value=e.message || '暂时无法查看' }
  finally { loading.value=false }
}
function review() {
  const missing=required.value.find(q=>!filled(answers.value[q.id]))
  if (missing) {
    invalid.value=missing.id
    uni.pageScrollTo?.({selector:'#q-'+missing.id,duration:200})
    return
  }
  issue.value=''
  checking.value=true
}
async function submit() {
  if (!checking.value || !canAnswer.value || sending.value) return
  const body=poll.value.questions.filter(q=>filled(answers.value[q.id])).map(q=>({question_id:q.id,value:answers.value[q.id]}))
  sending.value=true
  try {
    await api.respond(id.value,body,unit.value?.unit_id)
    submitted.value=true
    checking.value=false
    toast('已提交')
    uni.pageScrollTo?.({scrollTop:0,duration:0})
    if (unit.value) await load()
    updateList()
  } catch (e) {
    if (['ALREADY_VOTED','POLL_CLOSED'].includes(e.code)) {
      checking.value=false
      toast(e.message)
      await load()
      updateList()
    }
    else issue.value=(e.message || '提交失败')+'，已保留本次填写内容。'
  } finally { sending.value=false }
}
function updateList() {
  const pending=!!unit.value && poll.value.can_respond
  if (typeof getCurrentPages==='function') getCurrentPages().slice(-1)[0]?.getOpenerEventChannel?.()?.emit('submitted',pending)
}
async function loadResult() {
  try { result.value=(await api.pollResult(id.value)).results }
  catch (e) { toast(e.message) }
}
onLoad(query=>{id.value=query.id;return load()})
</script>
