<template>
  <section class="kb-stack kb-pad kb-panel">
    <div class="kb-line"><h2>文档质量巡检</h2>
      <el-button :loading="scanning" @click="scan">{{ scanning?'已核对 '+rows.length+' 份':'重新巡检' }}</el-button>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <small>按原件内容识别完全相同的文件。多库关联只计一次，巡检不更改文件或调用模型。</small>
    <div v-if="current&&!scanning&&!error" class="kb-record">
      <div class="kb-line"><b>重复原件 · {{ duplicates.length }} 份</b>
        <el-tag v-if="duplicates.length">{{ current.reviewed?'已复核':'待复核' }}</el-tag>
      </div>
      <p v-if="!current.checksum" role="alert">原件不可读，无法判重</p>
      <div v-for="d in duplicates" :key="d.id" class="kb-line">
        <div>{{ d.title }} · #{{ d.id }} · {{ status(d) }}<br><small>{{ kindLabels[d.kind] }} / {{ path(d.folder_id) }}</small></div>
        <button class="kb-link" @click="emit('select',d)">打开资料</button>
      </div>
      <el-button v-if="duplicates.length&&!current.reviewed" :disabled="busy" @click="emit('review',current.checksum)">保留副本并标记已复核</el-button>
    </div>
    <div class="kb-line"><div><b>知识库归属</b><br><small>{{ Object.keys(doc.locations||{}).map(k=>kindLabels[k]).join('、') }}</small></div>
      <button class="kb-link" @click="emit('jump',0)">查看关联</button></div>
    <div class="kb-line"><div><b>有效期 · {{ status(doc) }}</b><br><small>{{ doc.valid_from||'不限起始' }} 至 {{ doc.valid_until||'长期有效' }}</small></div>
      <button class="kb-link" @click="emit('period')">设置日期</button></div>
    <div class="kb-line"><div><b>切片覆盖</b><br><small>{{ doc.chunk_count }} 个切片 · {{ doc.slicing?.skip?.length||0 }} 段手动排除</small></div>
      <button class="kb-link" @click="emit('jump',1)">查看切片</button></div>
    <div class="kb-line"><div><b>版本追踪</b><br><small>当前修订 {{ doc.revision }} · {{ doc.edition||'未标注业务版本' }}</small></div>
      <button class="kb-link" @click="emit('jump',2)">版本对比</button></div>
    <div class="kb-line">
      <small role="status">已检查 {{ rows.length }} 份 · {{ issues.length }} 份待处理</small>
      <el-button :disabled="busy||doc.state!=='READY'" @click="emit('toggle')">{{ doc.active?'暂停检索':'恢复检索' }}</el-button>
    </div>
    <details v-if="issues.length">
      <summary>全库待处理清单</summary>
      <div v-for="row in issues" :key="row.document.id" class="kb-line">
        <button class="kb-link" @click="emit('select',row.document)">#{{ row.document.id }} {{ row.document.title }}</button>
        <small>{{ row.reasons.join('、') }}</small>
      </div>
    </details>
  </section>
</template>
<script setup>
import {ref,computed,watch,onBeforeUnmount} from 'vue'
import {cyberApi} from '@/shared/api'
import {kindLabels} from './cyberAdmin'
import {status} from './kbWorkspace'
const props=defineProps({doc:Object,busy:Boolean,path:Function})
const emit=defineEmits(['review','jump','toggle','period','select'])
const rows=ref([]),scanning=ref(false),error=ref('')
const current=computed(()=>rows.value.find(r=>r.document.id===props.doc.id))
const groups=computed(()=>{
  const map=new Map()
  for(const row of rows.value){
    if(!row.checksum)continue
    if(!map.has(row.checksum))map.set(row.checksum,[])
    map.get(row.checksum).push(row.document)
  }
  return map
})
const duplicates=computed(()=>(groups.value.get(current.value?.checksum)||[]).filter(d=>d.id!==props.doc.id))
const issues=computed(()=>rows.value.map(row=>{
  const reasons=[...row.issues]
  if(!row.reviewed&&groups.value.get(row.checksum)?.length>1)reasons.push('重复原件')
  return {...row,reasons}
}).filter(row=>row.reasons.length))
let seq=0
onBeforeUnmount(()=>seq++)
async function scan(){
  const ticket=++seq
  let after=0
  error.value='';rows.value=[];scanning.value=true
  try{
    do{
      const batch=await cyberApi.inspect(after)
      if(ticket!==seq)return
      rows.value.push(...batch.results)
      after=batch.after
    }while(after)
  }catch(e){if(ticket===seq)error.value=e.message}
  finally{if(ticket===seq)scanning.value=false}
}
watch(()=>props.doc.version,scan,{immediate:true})
</script>
