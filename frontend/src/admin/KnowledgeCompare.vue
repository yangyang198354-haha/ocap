<template>
  <section class="kb-panel kb-stack kb-pad">
    <div class="kb-line"><h2>历史版本</h2><el-tag>{{ versions.length }} 个原件版本</el-tag></div>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="versions.length===1" class="kb-hint">当前只有一个原件版本。替换文件后可在这里查看差异和回退。</p>
    <template v-if="versions.length>1">
      <div class="kb-comparison">
        <label>基准版本<select aria-label="基准版本" v-model="left"><option v-for="v in versions" :key="v.revision" :value="v.revision">{{ title(v) }}</option></select></label>
        <el-button @click="swap">交换版本</el-button>
        <label>对比版本<select aria-label="对比版本" v-model="right"><option v-for="v in versions" :key="v.revision" :value="v.revision">{{ title(v) }}</option></select></label>
      </div>
      <div class="kb-line">
        <div class="kb-row"><el-tag v-for="k in ['新增','删除','修改']" :key="k">{{ k }} {{ rows.filter(x=>x.label===k).length }}</el-tag></div>
        <label class="kb-row"><input type="checkbox" v-model="changes">仅看差异</label>
      </div>
      <p v-if="loading">正在对齐条文…</p>
      <p v-else-if="!shown.length&&!error">两个版本的正文内容一致。</p>
      <article class="kb-record" v-for="r in shown.slice(offset,offset+10)" :key="r.id">
        <div class="kb-row"><el-tag>{{ r.label }}</el-tag><b>{{ r.heading }}</b></div>
        <div class="kb-pair">
          <div v-for="side in ['before','after']" :key="side">
            <small>修订 {{ side==='before'?left:right }}</small>
            <p v-if="r[side]" class="kb-text">{{ r[side][0] }}<component :is="side==='before'?'del':'ins'">{{ r[side][1] }}</component>{{ r[side][2] }}</p>
            <p v-else>此版本无该条</p>
          </div>
        </div>
      </article>
      <div v-if="shown.length>10" class="kb-row">
        <el-button :disabled="!offset" @click="offset-=10">上一页</el-button>
        {{ offset+1 }}–{{ Math.min(offset+10,shown.length) }} / {{ shown.length }}
        <el-button :disabled="offset+10>=shown.length" @click="offset+=10">下一页</el-button>
      </div>
      <div class="kb-line">
        <small>按条号对齐，普通正文按来源与段落顺序对齐。回退会创建新修订。</small>
        <el-button type="primary" :disabled="busy||doc.state==='QUEUED'||target===doc.revision" @click="emit('rollback',target)">回退至修订 {{ target }}</el-button>
      </div>
    </template>
    <details v-if="versions.length"><summary>版本记录</summary>
      <div class="kb-line" v-for="v in versions" :key="v.revision">
        <span>{{ title(v) }} · {{ v.format }}</span>
        <button v-if="v.revision!==doc.revision" class="kb-link" @click="left=v.revision;right=doc.revision">与当前对比</button>
      </div>
    </details>
  </section>
</template>
<script setup>
import {computed,ref,watch} from 'vue'
import {cyberApi} from '@/shared/api'
const props=defineProps({doc:Object,busy:Boolean})
const emit=defineEmits(['rollback'])
const versions=ref([]),left=ref(),right=ref(),changes=ref(true),rows=ref([]),offset=ref(0),loading=ref(false),error=ref('')
const target=computed(()=>left.value===props.doc.revision?right.value:left.value)
const shown=computed(()=>changes.value?rows.value.filter(r=>r.label!=='未改'):rows.value)
const title=v=>'修订 '+v.revision+' · '+(v.edition||'未标注')+' · '+(v.source_date||'日期未知')+(v.revision===props.doc.revision?' · 当前':'')
function swap(){[left.value,right.value]=[right.value,left.value]}
function mark(a,b){
  if(!a)return null
  let i=0,j=0
  while(i<a.length&&i<b.length&&a[i]===b[i])i++
  while(j<a.length-i&&j<b.length-i&&a.at(-1-j)===b.at(-1-j))j++
  return [a.slice(0,i),a.slice(i,a.length-j),a.slice(a.length-j)]
}
let seq=0
watch(()=>props.doc.version,async()=>{
  seq++;rows.value=[];error.value='';versions.value=[]
  try{
    const data=await cyberApi.versions(props.doc.id)
    versions.value=[props.doc,...data.results]
    left.value=data.results[0]?.revision
    right.value=props.doc.revision
  }catch(e){error.value=e.message}
},{immediate:true})
watch(changes,()=>offset.value=0)
watch([left,right],async()=>{
  const request=++seq
  if(!left.value||!right.value)return
  offset.value=0;loading.value=true;error.value='';rows.value=[]
  try{
    const [before,after]=await Promise.all([left.value,right.value].map(async revision=>{
      const data=await cyberApi.sections(props.doc.id,{revision})
      return new Map(data.sections.map(item=>[item.id,item]))
    }))
    if(request!==seq)return
    rows.value=[...new Set([...before.keys(),...after.keys()])].map(id=>{
      const item=after.get(id)||before.get(id)
      const a=before.get(id)?.text||'',b=after.get(id)?.text||''
      return {id,heading:item.chapter+' '+item.label,label:a===b?'未改':!a?'新增':!b?'删除':'修改',before:mark(a,b),after:mark(b,a)}
    })
  }catch(e){if(request===seq)error.value=e.message}
  finally{if(request===seq)loading.value=false}
})
</script>
