<template>
  <div class="kb-stack">
    <section class="kb-panel kb-pad kb-stack">
      <div class="kb-line">
        <h2>{{ full?'完整编排测试':'指定专家' }}</h2>
        <small>{{ full?'自动路由、任务分派、回答整合和审核':'固定一个专家，不自动扩展任务，保留输出保护' }}</small>
      </div>
      <div class="kb-row" v-if="!full">
        <el-button v-for="(name,k) in experts" :key="k" :type="kind===k?'primary':'default'" :aria-pressed="kind===k" @click="kind=k">
          {{ name }} · {{ counts[k] }} 份
        </el-button>
      </div>
      <textarea aria-label="测试问题" v-model.trim="query" rows="3" maxlength="500" placeholder="输入需要测试的问题，请勿包含个人隐私"></textarea>
      <div class="kb-row"><small>示例题</small>
        <button class="kb-link" v-for="q in samples" :key="q" @click="query=q">{{q}}</button>
      </div>
      <p class="kb-hint" v-if="!configured">未配置可用的专用测试账号。请在后端设置 CYBER_LAB_USER_ID，并核对账号权限与赛博宇宙开关。检索评测仍可使用。</p>
      <div class="kb-line">
        <small>使用专用账号，可能产生模型费用。自由测试不计入命中率。</small>
        <div class="kb-row">
          <el-button :disabled="!query" @click="emit('add',{query,kind})">加入评测题库</el-button>
          <el-button type="primary" :loading="pending" :disabled="!configured||!query||running" @click="start">{{full?'运行完整编排':'开始独立测试'}}</el-button>
        </div>
      </div>
    </section>
    <p v-if="error" role="alert">{{error}}</p>
    <section v-if="result" class="kb-panel kb-pad kb-stack" aria-live="polite">
      <div class="kb-line">
        <h2>{{result.mode==='full'?'完整编排':'独立测试 · '+experts[result.kind]}}</h2>
        <div class="kb-row"><el-tag :type="running?'info':result.state==='COMPLETE'?'success':'warning'">{{stateName(result.state)}}</el-tag>
          <small v-if="result.total_ms!=null">总耗时 {{seconds(result.total_ms)}}</small>
          <button class="kb-link" @click="read(result.id)">刷新结果</button>
        </div>
      </div>
      <b>{{result.query}}</b>
      <p v-if="running">等待 Worker 执行，离开页面后仍会继续。可在最近测试中查看。</p>
      <div class="lab-stages">
        <button v-for="(name,k) in stages" :key="k" :class="{selected:stage===k}" :aria-pressed="stage===k" @click="stage=k">
          <b>{{name}}</b><small>{{stageStatus(k)}}</small>
          <strong>{{seconds(result.timings[k])}}</strong>
        </button>
      </div>
      <div class="kb-hint">
        <template v-if="stage==='review'">
          <b>{{review}}</b>
          <p v-for="item in result.review" :key="item">{{reviewText[item]||item}}</p>
        </template>
        <template v-else-if="stage==='retrieve'">
          <div v-for="record in result.retrieval" :key="record.task" class="lab-case">
            <b>{{experts[record.kind]}} · {{ record.hits.length }} 条检索结果</b>
            <p v-for="(h,i) in record.hits" :key="i">{{i+1}}. {{source(h)}}</p>
            <button class="kb-link" @click="emit('add',{kind:record.kind,query:result.query})">设置预期文档</button>
          </div>
          <small v-if="!result.retrieval.length">暂无知识库检索记录</small>
        </template>
        <template v-else>
          <div v-for="t in result.tasks" :key="t.id">{{t.id}} · {{experts[t.domain]||t.expert}} · {{t.domain}} · {{stateName(t.status)}} {{t.error_code}}</div>
          <small v-if="!result.tasks.length">暂无任务记录</small>
          <p v-if="stage==='fuse'||stage==='publish'">{{outcomes[result.outcome]||result.outcome}}</p>
        </template>
      </div>
      <p v-if="result.code" role="alert">{{result.code}}</p>
      <p v-if="result.answer" class="kb-text">{{result.answer}}</p>
      <div v-if="result.citations.length">
        <b>最终引用 · {{result.citations.length}}</b>
        <p v-for="(h,i) in result.citations" :key="i">{{source(h)}}</p>
      </div>
      <div class="kb-line">
        <small>检索命中与最终引用分别记录</small>
        <el-button v-if="result.mode==='single'" @click="sameQuestion">同题完整编排</el-button>
      </div>
    </section>
    <section class="kb-panel kb-pad kb-stack">
      <h2>我的最近测试</h2>
      <small v-if="!history.length">暂无记录</small>
      <button class="lab-item" v-for="item in history" :key="item.id" @click="open(item)">
        <b>{{item.query}}</b><small>{{item.mode==='full'?'完整编排':experts[item.kind]}} · {{stateName(item.state)}} · {{new Date(item.created_at).toLocaleString()}}</small>
      </button>
    </section>
  </div>
</template>
<script setup>
import {computed,ref,onBeforeUnmount,watch} from 'vue'
import {cyberApi} from '@/shared/api'
import {experts} from './kbWorkspace'
const props=defineProps({full:Boolean,active:Boolean,counts:Object,configured:Boolean,history:Array})
const emit=defineEmits(['flow','reload','add'])
const kind=ref('GENERAL'),query=ref(''),stage=ref('retrieve'),pending=ref(false),result=ref(null),error=ref('')
const stages={route:'路由',plan:'任务分派',retrieve:'检索',expert:'专家回答',fuse:'整合',review:'审核',publish:'输出'}
const reviewText={statute_review_passed:'法规依据核验通过',statute_review_fallback:'法规审核后降级输出',legal_gap_fallback:'法律依据不足，输出受限',trusted_empty_result:'未检索到证据，使用受控空结果',output_review_skipped:'仅执行本地输出保护',review_retained_documents:'保留已核实文档',review_removed_claim:'删除未核实结论',review_reduced_scope:'缩小回答范围'}
const outcomes={REJECTED:'审核拦截',ANSWER:'已回答',NO_EVIDENCE:'缺少证据',CLARIFY:'需澄清',PARTIAL:'部分回答'}
const running=computed(()=>['QUEUED','RUNNING'].includes(result.value?.state))
const review=computed(()=>result.value.outcome==='REJECTED'?'审核拦截':result.value.state==='COMPLETE'?'已通过输出保护':stageStatus('review'))
const samples=computed(()=>props.full?['公共通道堆物有哪些小区规定和法律依据？','案件材料涉及哪些法律条文？']:{
  GENERAL:['装修前需要登记吗？','业主大会如何发出会议通知？'],
  CASE:['案件材料有哪些证据？','管理规约包含哪些内容？'],
  LAW:['业主共同决定事项适用哪条法律？','民法典第二百七十八条']
}[kind.value])
const stateName=k=>({QUEUED:'排队中',RUNNING:'执行中',COMPLETE:'已完成',FAILED:'失败',SKIPPED:'已跳过',PLANNED:'已分派',CANCELLED:'已取消'})[k]||k
const seconds=v=>v==null?'—':(v/1000).toFixed(2)+' 秒'
function stageStatus(k){
  const r=result.value
  if(r.mode==='single'&&k==='route')return '固定专家'
  if(k==='review'&&r.outcome==='REJECTED')return '拦截'
  return stateName(r.stages[k])||(r.timings[k]!=null?'已记录':running.value?'等待中':'无记录')
}
function source(h){
  return [experts[h.kind]||h.kind,h.title,h.source_id,h.article,h.locator].filter(Boolean).join(' · ')
}
let ticket=0,timer,closed=false
function clear(){ticket++;clearTimeout(timer);error.value='';result.value=null}
function fill(r){clear();kind.value=r.kind;query.value=r.query}
defineExpose({fill})
function sameQuestion(){query.value=result.value.query;clear();emit('flow')}
function open(item){fill({query:item.query,kind:item.kind||kind.value});read(item.id)}
async function read(id){
  clearTimeout(timer)
  const seq=++ticket
  try{
    const row=await cyberApi.labRun(id)
    if(seq!==ticket)return
    const wasRunning=running.value
    result.value=row;error.value=''
    if(row.outcome==='REJECTED')stage.value='review'
    if(running.value&&props.active)timer=setTimeout(()=>read(id),2200)
    else if(wasRunning||pending.value)emit('reload')
  }catch(e){if(seq===ticket)error.value=e.message}
}
async function start(){
  if(pending.value||running.value||!query.value)return
  pending.value=true;clear();stage.value='retrieve'
  try{
    const submitted=await cyberApi.labAction({action:'run',mode:props.full?'full':'single',kind:kind.value,query:query.value})
    if(!closed){emit('reload');await read(submitted.id)}
  }catch(e){error.value=e.message}
  finally{pending.value=false}
}
watch(()=>props.full,()=>{
  if(props.active&&!running.value&&result.value&&props.full!==(result.value.mode==='full'))clear()
})
watch(()=>props.active,visible=>{
  clearTimeout(timer)
  if(visible&&running.value)read(result.value.id)
})
onBeforeUnmount(()=>{closed=true;clear()})
</script>
