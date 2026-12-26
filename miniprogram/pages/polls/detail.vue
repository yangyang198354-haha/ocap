<template>
  <ThemeRoot>
    <UiState v-if="loading || failure" :loading="loading" :error="failure" @retry="load" />
    <RepresentativeResult v-else-if="poll?.status==='CLOSED'" :poll="poll" :result="result" @retry="loadResult" />
    <view v-else-if="poll" class="wb" :class="{'ui-safe':canAnswer}">
      <view class="wb-card">
        <view class="wb-note">{{ scopeLabel(poll) }} · {{ poll.questions.length }} 道题</view>
        <view class="ui-heading">{{ poll.title }}</view>
        <view v-if="poll.description" class="ui-help">{{ poll.description }}</view>
        <view class="wb-note">{{ formatDateTime(poll.deadline) }} 截止</view>
        <view v-if="submitted || poll.my_response" class="ui-label">你已提交，本次回答无法修改。截止后可查看汇总结果。</view>
        <view v-else-if="!poll.can_respond" class="ui-help">你不在本次参与范围内，截止后可查看汇总结果。</view>
        <view v-else class="ui-help">每人仅可提交一次，截止前不展示汇总结果。</view>
      </view>
      <Questions :questions="poll.questions" :answers="answers" :readonly="!canAnswer" :invalid="invalid" @change="choose" />
      <view v-if="canAnswer" class="wb-dock">
        <view class="ui-grow wb-note">
          <view v-if="required.length">必答进度 {{ complete }} / {{ required.length }}</view>
          <view v-else>全部为选答题</view>
          <view v-if="required.length" class="ui-track"><view class="ui-fill" :style="{width:complete/required.length*100+'%'}" /></view>
        </view>
        <button class="wb-button main" @click="review">{{ rep ? '提交表决' : '提交答卷' }}</button>
      </view>
      <UiSheet v-if="checking" :busy="sending" title="提交前核对" @close="checking=false">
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
  </ThemeRoot>
</template>
<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import UiSheet from '@/components/UiSheet.vue'
import UiState from '@/components/UiState.vue'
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

const poll=ref(null),result=ref(null),answers=reactive({}),id=ref('')
const loading=ref(false),failure=ref(''),sending=ref(false),issue=ref(''),invalid=ref(null),checking=ref(false),submitted=ref(false)
const sharePage = usePageShare('polls', () => loading.value || failure.value ? null : poll.value)
onShareAppMessage(sharePage.message)
onShareTimeline(sharePage.timeline)

const rep=computed(()=>poll.value?.kind==='REP_VOTE')
const canAnswer=computed(()=>poll.value?.status==='OPEN' && poll.value.can_respond && !poll.value.my_response && !submitted.value)
const required=computed(()=>poll.value.questions.filter(q=>q.required))
const filled=v=>Array.isArray(v) ? v.length>0 : !!String(v??'').trim()
const complete=computed(()=>required.value.filter(q=>filled(answers[q.id])).length)
function choose(key,value) {
  if (!canAnswer.value || checking.value) return
  answers[key]=value
  if (invalid.value===key && filled(value)) invalid.value=null
}
async function load() {
  if (!validShareId(id.value)) { failure.value='无效的活动编号'; return }
  loading.value=true
  failure.value=''
  try {
    const data=await pollDetail(id.value)
    poll.value=data
    for (const row of data.my_response || []) {
      const q=data.questions.find(q=>q.id===row.question_id)
      answers[row.question_id]=q?.qtype==='MULTI' && typeof row.value==='string' ? row.value.split(',') : row.value
    }
    if (data.status==='CLOSED') {
      if (rep.value) uni.setNavigationBarTitle?.({title:'决议详情'})
      result.value=data.results
      if (!result.value) await loadResult()
    } else if (rep.value) uni.setNavigationBarTitle?.({title:'业主代表表决'})
  } catch (e) { failure.value=e.message || '暂时无法查看' }
  finally { loading.value=false }
}
function review() {
  const missing=required.value.find(q=>!filled(answers[q.id]))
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
  const body=poll.value.questions.filter(q=>filled(answers[q.id])).map(q=>({question_id:q.id,value:answers[q.id]}))
  sending.value=true
  try {
    await api.respond(id.value,body)
    submitted.value=true
    checking.value=false
    toast('已提交')
    uni.pageScrollTo?.({scrollTop:0,duration:0})
    if (typeof getCurrentPages==='function') getCurrentPages().slice(-1)[0]?.getOpenerEventChannel?.()?.emit('submitted')
  } catch (e) {
    if (['ALREADY_VOTED','POLL_CLOSED'].includes(e.code)) { checking.value=false; await load() }
    else issue.value=(e.message || '提交失败')+'，已保留本次填写内容。'
  } finally { sending.value=false }
}
async function loadResult() {
  try { result.value=(await api.pollResult(id.value)).results }
  catch (e) { toast(e.message) }
}
onLoad(query=>{id.value=query.id;return load()})
</script>
