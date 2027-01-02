<template>
  <form class="kb-panel kb-stack kb-pad" @submit.prevent="run">
    <div class="kb-line"><h2>检索测试</h2><small>调用实际 RAG 检索，可能产生嵌入费用，不生成回答</small></div>
    <div class="kb-row">
      <select v-model="scope" aria-label="检索专家" :disabled="busy" @change="changeScope">
        <option v-for="(label,k) in kindLabels" :key="k" :value="k">{{ label }} · {{ experts[k] }}</option>
        <option value="ALL">跨库联合检索 · 去重</option>
      </select>
      <el-tag v-if="target" :closable="!fixed" @close="reset">仅 {{ target.title }}</el-tag>
      <small v-else>{{ scope==='ALL'?'按共享原件去重':available+' 份可检索' }}</small>
    </div>
    <textarea v-model="q" rows="3" maxlength="500" aria-label="测试问题" placeholder="输入要检索的问题或关键词" :disabled="busy" @input="result=null"></textarea>
    <div class="kb-line">
      <button class="kb-link" type="button" @click="emit('browse',scope==='ALL'?'':scope)">查看该库资料</button>
      <el-button type="primary" native-type="submit" :loading="busy" :disabled="!q.trim()||!available">开始检索</el-button>
    </div>
    <p v-if="!available" class="kb-hint">{{ target?'此文档未关联该库或当前不可检索。':'此库暂无可检索资料，请先上传或启用资料。' }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <template v-if="result">
      <b role="status">{{ result.results.length }} 条命中 · {{ new Set(result.results.map(r=>r.id)).size }} 份文档 · {{ result.elapsed_ms }} ms</b>
      <p v-if="!result.results.length">没有命中。请检查检索范围、资料状态或更改关键词。</p>
      <article class="kb-record" v-for="(hit,i) in result.results" :key="i">
        <div class="kb-line"><b>{{ i+1 }}　{{ hit.title }} {{ hit.article }}</b><small>{{ kindLabels[hit.kind] }} · 排序分 {{ hit.score }}</small></div>
        <div class="kb-text">{{ hit.text }}</div>
        <button type="button" class="kb-link" @click="locate(hit)">{{ hit.locator }} · 定位切片 {{ hit.chunk_no+1 }}</button>
      </article>
    </template>
  </form>
</template>
<script setup>
import {computed, ref} from 'vue'
import {cyberApi} from '@/shared/api'
import {kindLabels} from './cyberAdmin'
import {experts,ready} from './kbWorkspace'
const props=defineProps({scope:String,doc:Object,stats:Object,fixed:Boolean,initialQuery:String})
const emit=defineEmits(['browse','locate'])
const scope=ref(props.doc?.kind||props.scope||'GENERAL'),target=ref(props.doc)
const q=ref(props.initialQuery||target.value?.title||''),busy=ref(false),error=ref(''),result=ref(null)
const available=computed(()=>{
  if(target.value){
    const d=target.value
    if(!ready(d))return 0
    return Number(scope.value==='ALL'||scope.value in (d.locations||{[d.kind]:null}))
  }
  return scope.value==='ALL'?Number(Object.values(props.stats).some(s=>s.ready)):props.stats[scope.value]?.ready||0
})
function changeScope(){result.value=null;error.value=''}
function reset(){target.value=null;error.value='';result.value=null}
async function run(){
  if(busy.value||!available.value||!q.value.trim())return
  busy.value=true;result.value=null;error.value=''
  const doc=target.value
  try{
    const data=await cyberApi.retrieve({kind:scope.value,q:q.value.trim(),document_id:doc?.id})
    if(doc===target.value)result.value=data
  }catch(e){error.value=e.message}
  finally{busy.value=false}
}
async function locate(hit){
  try{
    const doc=await cyberApi.document(hit.id)
    if(doc.revision!==hit.revision||!(hit.kind in (doc.locations||{[doc.kind]:null}))||!ready(doc))throw Error('文档状态已变化，请重新检索')
    emit('locate',doc,2,hit.chunk_no)
  }catch(e){error.value=e.message}
}
</script>
