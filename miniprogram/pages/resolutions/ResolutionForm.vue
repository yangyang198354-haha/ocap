<template>
  <view class="wb-form">
    <view v-if="previous" class="wb-info res-hint">{{ withdrawn?'沿用原记录，重新发起审批':'重新发起自 '+origin.title+'，请重新添加附件' }} · {{ recordNo(previous.id) }}</view>
    <view v-if="origin || withdrawn?.origin_id" class="wb-card">
      <view class="res-subtitle">重新发起说明</view>
      <view v-if="preview" class="res-prose">{{ reason || '原决议未通过，本次重新发起并独立表决。' }}</view>
      <textarea v-else v-model="reason" class="wb-field" maxlength="2000" auto-height placeholder="选填，说明原决议未通过后做了哪些调整" />
    </view>
    <template v-if="preview">
      <view class="wb-info">提交前预览 · 尚未发起</view>
      <view class="res-overview"><view class="res-heading">{{ title }}</view><view class="wb-note">{{ selected.name }} {{ needDeadline ? date+' '+time+' 截止':'' }}</view></view>
      <view class="wb-card"><view class="res-subtitle">决议正文</view><view class="res-prose">{{ content }}</view></view>
    </template>
    <view v-else class="wb-card">
      <text class="wb-label">决议标题</text>
      <input v-model="title" class="wb-field" maxlength="200" placeholder="标题" />
      <text class="wb-label">决议正文</text>
      <textarea v-model="content" class="wb-field res-editor" maxlength="20000" placeholder="说明决议背景、具体方案和执行安排" />
      <view class="res-counter">{{ content.length }} / 20000</view>
    </view>
    <view v-if="attachments.length || (!preview && !withdrawn)" class="wb-card">
      <view class="res-subtitle">相关附件 · {{ attachments.length }}</view>
      <WorkFiles :files="attachments" purpose="RESOLUTION" :disabled="saving || uploading" :readonly="preview || !!withdrawn"
        @add="attachments.push($event)" @remove="attachments.splice($event,1)" @busy="uploading=$event" />
      <view v-if="withdrawn" class="wb-note">沿用原决议附件</view>
    </view>
    <view class="wb-card">
      <view class="res-subtitle">审批与表决</view>
      <template v-if="!preview">
        <picker :range="flows" range-key="label" :value="flowIndex" @change="flowIndex=Number($event.detail.value)">
          <view class="wb-field">{{ selected?.label || '请选择审批流程' }} ›</view>
        </picker>
        <view v-if="!flows.length" class="wb-note" @click="loadOptions">{{ loading?'加载中…':'无可用审批流程，点击重试' }}</view>
        <template v-if="needDeadline">
          <view class="wb-label">表决截止时间{{ minutes?' · 不少于 '+minutes+' 分钟':'' }}</view>
          <DeadlineFields v-model:date="date" v-model:time="time" />
        </template>
      </template>
      <view v-if="selected" class="res-rule">{{ needDeadline ? ruleText(rule || fallbackRule)+'截止后按结算时的基数统计。' : '提交后由指定负责人审批，审批结束后所有已登录用户可查看。' }}</view>
    </view>
    <view class="wb-dock">
      <button class="wb-button" :disabled="saving || uploading" @click="cancel">{{ preview?'返回修改':'取消' }}</button>
      <button v-if="!preview" class="wb-button" :disabled="saving || uploading" @click="review">预览</button>
      <button class="wb-button main" :disabled="saving || uploading" @click="confirm">{{ saving?'提交中…':'提交决议' }}</button>
    </view>
  </view>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '@/utils/api'
import { toast } from '@/utils/workbench'
import WorkFiles from '@/components/WorkFiles.vue'
import DeadlineFields from '@/components/DeadlineFields.vue'
import { recordNo, ruleText } from './presentation'

const props=defineProps({origin:Object,withdrawn:Object,rule:Object})
const emit=defineEmits(['cancel','saved'])
const previous=props.withdrawn || props.origin
const reason=ref(props.withdrawn?.reissue_reason || '')
const title=ref(previous?.title || ''), content=ref(previous?.content || '')
const date=ref(''), time=ref(''), minutes=ref(0), flowIndex=ref(-1), flows=ref([])
const attachments=ref([...(props.withdrawn?.attachments || [])]), fallbackRule=ref(null)
const uploading=ref(false), saving=ref(false), loading=ref(false), preview=ref(false)
const selected=computed(()=>flows.value[flowIndex.value])
const needDeadline=computed(()=>selected.value?.mode==='HALF_MAJORITY')
const dirty=computed(()=>reason.value!==(props.withdrawn?.reissue_reason || '') || title.value!==(previous?.title || '') || content.value!==(previous?.content || '') ||
  !!date.value || !!time.value || attachments.value.some(f=>f.tempPath) || flowIndex.value>=0 && flows.value.length>1)

function cancel() {
  if(preview.value){preview.value=false;uni.pageScrollTo?.({scrollTop:0,duration:0});return}
  if(!dirty.value)return emit('cancel')
  uni.showModal({title:'放弃本次填写？',content:'未提交的内容会清空，原决议不受影响。',confirmText:'放弃填写',cancelText:'继续填写',
    success:res=>{if(res.confirm)emit('cancel')}})
}
function invalid(message) { toast(message); return false }
function validate() {
  if(!title.value.trim() || !content.value.trim())return invalid('请填写决议标题和正文')
  if(!selected.value)return invalid('请选择审批流程')
  if(needDeadline.value){
    const end=Date.parse(date.value+'T'+time.value+':00')
    if(!Number.isFinite(end))return invalid('请选择表决截止时间')
    if(end<=Date.now()+minutes.value*60000)return invalid(minutes.value?'表决窗口不得少于 '+minutes.value+' 分钟':'请选择将来的截止时间')
  }
  return true
}
function review() {
  if(!validate())return
  preview.value=true
  uni.pageScrollTo?.({scrollTop:0,duration:0})
}
function confirm() {
  if(!validate() || saving.value || uploading.value)return
  uni.showModal({title:'确认提交决议',content:title.value.trim()+'\n'+(needDeadline.value?'提交后所有已登录用户可查看，表决截止于 '+date.value+' '+time.value:'由指定负责人审批，结束后所有已登录用户可查看。'),
    confirmText:'确认提交', success:r=>{if(r.confirm)submit()}})
}
async function submit() {
  if(saving.value || uploading.value || !validate())return
  saving.value=true
  const body={...((props.origin || props.withdrawn?.origin_id) ? {reissue_reason:reason.value.trim()} : {}),
    title:title.value.trim(),content:content.value.trim(),approval_flow_id:selected.value.id,
    ...(needDeadline.value?{vote_deadline:new Date(date.value+'T'+time.value+':00').toISOString()}:{})}
  try {
    if(props.withdrawn)await api.resubmitResolution(previous.id,body)
    else await api.createResolution({...body,attachment_ids:attachments.value.map(f=>f.id),...(props.origin?{origin_id:previous.id}:{})})
    toast('已提交审批')
    emit('saved')
  }catch(e){toast(e.message)}
  finally{saving.value=false}
}
async function loadOptions(){
  if(loading.value)return
  loading.value=true
  const [a,b,c]=await Promise.allSettled([api.flows('RESOLUTION'),api.limits(),props.rule?null:api.resolutions('mine',{discovery:1,page_size:1})])
  flows.value=(a.value?.results || a.value || []).map(f=>({...f,label:f.name+' · '+(f.mode==='HALF_MAJORITY'?'集体表决':'指定审批')}))
  if(flows.value.length===1)flowIndex.value=0
  minutes.value=Number(b.value?.vote_min_window_minutes || 0)
  fallbackRule.value=c.value?.rule
  loading.value=false
}
onMounted(loadOptions)
</script>
