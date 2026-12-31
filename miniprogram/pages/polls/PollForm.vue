<template>
  <view class="ui-safe">
    <template v-if="preview">
      <view class="wb-card">
        <view class="wb-note">发布预览 · 仅供核对，尚未发布</view>
        <view class="ui-heading">{{ title }}</view>
        <view class="ui-help">{{ description }}</view>
        <view>{{ scopeLabel(payload) }}</view>
        <view class="wb-note">{{ date }} {{ time }} 截止</view>
      </view>
      <view v-if="files.length" class="wb-card"><view class="ui-label">相关附件</view><WorkFiles :files="files" readonly /></view>
      <Questions :questions="previewRows" readonly />
    </template>
    <template v-else>
      <view class="ui-heading">{{ kind==='REP_VOTE' ? '发起表决' : '发起征集' }}</view>
      <view class="wb-card">
        <view class="ui-label">标题</view>
        <input v-model="title" maxlength="200" class="wb-field" placeholder="标题" />
        <view class="ui-label">{{ kind==='REP_VOTE'?'表决事项':'征集说明' }}（选填）</view>
        <textarea v-model="description" class="wb-field" maxlength="5000" auto-height placeholder="介绍背景与目的" />
        <view class="ui-label">相关附件 · {{ files.length }} 份</view>
        <WorkFiles :files="files" purpose="POLL" :disabled="saving || uploading"
          @add="files.push($event)" @remove="files.splice($event,1)" @busy="uploading=$event" />
        <view class="ui-label">参与范围</view>
        <picker v-if="kind==='SURVEY'" :range="scopes" :value="scopeIndex" @change="scopeIndex=Number($event.detail.value)">
          <view class="wb-field">{{ scopes[scopeIndex] }} ⌄</view>
        </picker>
        <view v-else class="wb-note">仅受邀业主代表</view>
        <view v-if="kind==='SURVEY'" class="ui-help">每个专有部分限交一份。参与名单展示头像，仅本人可查看自己的答案。</view>
        <view class="ui-label">截止时间</view>
        <view v-if="minutes" class="ui-help">距离截止至少 {{ minutes }} 分钟</view>
        <DeadlineFields v-model:date="date" v-model:time="time" />
      </view>
      <view class="ui-section ui-between"><text class="wb-title">题目设置</text><text class="wb-note">共 {{ questions.length }} 题</text></view>
      <view v-for="(q,i) in questions" :key="q.key" :id="'edit-'+q.key" class="wb-card">
        <view class="ui-between">
          <text>第 {{ i+1 }} 题</text>
          <view v-if="questions.length>1" class="ui-row">
            <view v-if="i" class="ui-inline" @click="move(i)">上移</view>
            <view class="ui-inline" @click="drop=i;sheet='remove'">删除题目</view>
          </view>
        </view>
        <input v-model="q.title" class="wb-field" maxlength="500" :placeholder="'题目 '+(i+1)" />
        <picker :range="types" range-key="label" :value="q.type" @change="changeType(q,$event)">
          <view class="wb-field">{{ types[q.type].label }} ⌄</view>
        </picker>
        <template v-if="isChoice(q)">
          <view v-for="(_,j) in q.options" :key="j" class="ui-row">
            <input v-model="q.options[j]" class="wb-field ui-grow" maxlength="200" :placeholder="'选项 '+(j+1)" />
            <view v-if="q.options.length>2" class="ui-inline" @click="q.options.splice(j,1)">删除</view>
          </view>
          <button v-if="q.options.length<10" class="wb-button small" @click="q.options.push('')">＋ 添加选项</button>
        </template>
        <view v-else class="ui-help">{{ hints[q.type] }}</view>
        <label class="ui-item ui-between">必答题<switch :checked="q.required" @change="q.required=$event.detail.value" /></label>
        <view v-if="bad===q.key" class="ui-error">{{ issue }}</view>
      </view>
      <button v-if="questions.length<limit" class="wb-button" @click="questions.push(newQuestion())">＋ 添加题目</button>
      <view class="ui-help">截止前，发起人也无法查看汇总结果。</view>
    </template>
    <view class="wb-dock">
      <view v-if="issue && !sheet && !bad" class="ui-error">{{ issue }}</view>
      <button class="wb-button" :disabled="saving || uploading" @click="back">{{ preview ? '返回修改' : '取消' }}</button>
      <button class="wb-button main" :disabled="saving || uploading" @click="proceed">{{ preview ? '发布' : '预览' }}</button>
    </view>
    <UiSheet v-if="sheet" :title="titles[sheet]" :busy="saving" @close="sheet=''">
      <template v-if="sheet==='publish'">
        <view class="ui-label">{{ title }}</view>
        <view class="ui-help">{{ scopeLabel(payload) }} · {{ questions.length }} 道题 · {{ date }} {{ time }} 截止</view>
        <view v-if="issue" class="ui-error">{{ issue }}</view>
        <button class="wb-button main" :disabled="saving" @click="submit">{{ saving ? '发布中…' : '确认发布' }}</button>
      </template>
      <template v-else>
        <view class="ui-help">{{ sheet==='remove' ? '将移除此题及其选项。' : '未发布的内容将丢失。' }}</view>
        <button class="wb-button danger" @click="discard">{{ sheet==='remove' ? '确认删除' : '放弃编辑' }}</button>
      </template>
    </UiSheet>
  </view>
</template>
<script setup>
import { computed,ref,onMounted,onUnmounted } from 'vue'
import { api } from '@/utils/api'
import { toast } from '@/utils/workbench'
import DeadlineFields from '@/components/DeadlineFields.vue'
import UiSheet from '@/components/UiSheet.vue'
import { names,scopeLabel } from './pollPresentation'
import WorkFiles from '@/components/WorkFiles.vue'
import Questions from './Questions.vue'
const props=defineProps({kind:{type:String,default:'SURVEY'}})
const emit=defineEmits(['saved','cancel'])
const types=Object.keys(names).map(value=>({label:names[value],value}))
const hints=['同意、反对、弃权','','','1 至 5 分','最多填写 200 个字符']
const scopes=['仅产权业主','产权业主和同住人']
const titles={publish:'确认发布',remove:'删除这道题？',exit:'放弃本次编辑？'}
const files=ref([]),uploading=ref(false)
const title=ref(''),description=ref(''),scopeIndex=ref(1),date=ref(''),time=ref('')
const preview=ref(false),saving=ref(false),sheet=ref(''),drop=ref(0),issue=ref(''),bad=ref(0),limit=ref(50)
const minutes=ref(0)
let key=0
function newQuestion() {return {key:++key,title:'',type:0,required:true,options:['','']}}
const questions=ref([newQuestion()])
const isChoice=q=>['SINGLE','MULTI'].includes(types[q.type].value)
function changeType(q,e) { q.type=Number(e.detail.value) }
function move(i) { questions.value.splice(i-1,0,...questions.value.splice(i,1)) }
function back() {
  issue.value=''
  if (preview.value) preview.value=false
  else sheet.value='exit'
}
function discard() {
  if (sheet.value==='remove') questions.value.splice(drop.value,1)
  else emit('cancel')
  sheet.value=''
}
const payload=computed(()=>({
  kind:props.kind,
  ...(files.value.length ? {attachment_ids:files.value.map(f=>f.id)} : {}),
  ...(props.kind==='SURVEY'?{survey_scope:scopeIndex.value?'OWNERS_AND_RESIDENTS':'OWNERS_ONLY'}:{}),
  title:title.value.trim(),description:description.value.trim(),
  questions:questions.value.map(q=>({title:q.title.trim(),qtype:types[q.type].value,required:q.required,
    options:isChoice(q)?q.options.map(s=>s.trim()):[]}))
}))
const previewRows=computed(()=>payload.value.questions.map((q,i)=>({...q,id:i+1})))
function deadline() { return new Date(date.value+'T'+time.value+':00') }
function proceed() {
  bad.value=0
  issue.value=''
  if (!payload.value.title) issue.value='请填写标题'
  else if (!(deadline()>new Date())) issue.value='请选择未来的截止时间'
  else if (deadline().getTime()<Date.now()+minutes.value*60000) issue.value='截止需至少 '+minutes.value+' 分钟后'
  else if (questions.value.length>limit.value) issue.value='最多 '+limit.value+' 题'
  if (issue.value) { uni.pageScrollTo?.({scrollTop:0}); return }
  for (const [i,q] of payload.value.questions.entries()) {
    if (!q.title) issue.value='请填写题目'
    else if (q.options.some(s=>!s) || new Set(q.options).size!==q.options.length) issue.value='请补齐选项并避免重复'
    else if (q.qtype==='MULTI' && q.options.some(s=>s.includes(','))) issue.value='多选选项请使用中文逗号'
    else if (q.qtype==='MULTI' && q.options.join(',').length>200) issue.value='多选答案合计不能超过 200 个字符（含分隔符）'
    if (issue.value) {
      bad.value=questions.value[i].key
      uni.pageScrollTo?.({selector:'#edit-'+bad.value})
      return
    }
  }
  if (preview.value) sheet.value='publish'
  else { preview.value=true; uni.pageScrollTo?.({scrollTop:0,duration:0}) }
}
async function submit() {
  if (saving.value || sheet.value!=='publish') return
  saving.value=true
  try {
    await api.createPoll({...payload.value,deadline:deadline().toISOString()})
    toast('已发布')
    emit('saved')
  } catch(e) { issue.value=e.message || '发布失败，请重试' }
  finally { saving.value=false }
}
onMounted(()=>{
  uni.enableAlertBeforeUnload?.({message:'本次编辑尚未发布，确定离开？'})
  api.limits().then(data=>{limit.value=Number(data.poll_max_questions)||50;minutes.value=Number(data.vote_min_window_minutes)||0}).catch(()=>{})
})
onUnmounted(()=>uni.disableAlertBeforeUnload?.())
</script>
