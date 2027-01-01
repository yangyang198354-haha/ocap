<template>
  <el-drawer v-model="visible" size="min(600px, 97vw)" :title="row?.title" class="kb-drawer" @close="dispose">
    <div v-if="row" class="kb-ui kb-stack">
      <div class="kb-line"><b>{{ kindLabels[row.kind] }} / {{ row.format }}</b><span>{{ status(row) }}</span></div>
      <div class="kb-tabs">
        <button v-for="(label,index) in ['基本信息','原文预览','文本切片']" :key="label" :class="{current:mode===index}" @click="show(index)">{{ label }}</button>
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
      <div v-if="busy" role="status">正在加载…</div>
      <template v-else-if="mode===0">
        <div class="kb-line" v-for="[title,value] in info" :key="title"><small>{{ title }}</small><span>{{ value ?? '—' }}</span></div>
        <div class="kb-hint">{{ ready(row) ? '可供' + experts[row.kind] + '检索。索引就绪不代表文件现行有效。' : '此资料当前不参与检索。' }}</div>
      </template>
      <template v-else-if="mode===1">
        <template v-if="text"><small v-if="row.format==='DOCX'">Word 正文预览 · 原始版式和嵌入图片请下载查看</small><div class="kb-paper">{{ text }}</div></template>
        <iframe v-else-if="url && row.format==='PDF'" title="PDF 原文" :src="url" class="kb-pdf"></iframe>
        <img v-else-if="url" :src="url" :alt="row.title" style="max-width:100%">
      </template>
      <template v-else>
        <div class="kb-line"><b>共 {{ total }} 个切片</b>
          <select v-if="total" aria-label="定位切片" :value="start" @change="loadChunks(Number($event.target.value))">
            <option v-for="n in total" :key="n" :value="n-1">切片 {{ n }}</option>
          </select>
        </div>
        <article v-for="item in chunks" :key="item.id" class="kb-record" :class="{matched:item.chunk_no===start}">
          <div class="kb-line"><b>切片 {{ item.chunk_no+1 }}</b><small>{{ item.locator }} · {{ item.text.length }} 字 · {{ item.dimension }} 维</small></div>
          <div class="kb-text">{{ item.text }}</div>
        </article>
        <div class="kb-line"><el-button :disabled="start<3" @click="loadChunks(Math.max(0,Math.floor(start/3)*3-3))">上一组</el-button><el-button :disabled="Math.floor(start/3)*3+3>=total" @click="loadChunks(Math.floor(start/3)*3+3)">下一组</el-button></div>
      </template>
      <div class="kb-row">
        <el-button :loading="downloading" @click="download">下载原文</el-button>
        <el-button @click="act('edit')">编辑资料</el-button>
        <el-button v-if="ready(row)" type="primary" @click="act('test')">检索测试</el-button>
      </div>
    </div>
  </el-drawer>
</template>
<script setup>
import { ref, computed, onBeforeUnmount } from 'vue'
import { cyberApi } from '@/shared/api'
import { kindLabels } from './cyberAdmin'
import { experts, ready, status } from './kbWorkspace'
const props = defineProps({ path: Function })
const emit = defineEmits(['edit','test'])
const visible=ref(false), row=ref(null), mode=ref(0), error=ref(''), busy=ref(false), downloading=ref(false)
const chunks=ref([]), total=ref(0), start=ref(0), text=ref(''), url=ref('')
let seq=0
const info=computed(()=>{
  const r=row.value
  return [['目录',props.path(r.folder_id)],['文档编号',r.id],['业务版本',r.edition||'未标注'],['索引修订',r.revision],
    ['资料日期',r.source_date],['当前切片',r.chunk_count],['备注',r.note||'未填写']]
})
function dispose(){
  seq++
  if(url.value) URL.revokeObjectURL(url.value)
  url.value='';text.value='';chunks.value=[];total.value=0;error.value='';busy.value=false
}
onBeforeUnmount(dispose)
function act(type){visible.value=false;emit(type,row.value)}
function open(doc, tab=0, index=0){row.value=doc;visible.value=true;show(tab,index)}
defineExpose({open})
async function show(tab,index=0){
  dispose();mode.value=tab
  if(tab===2) return loadChunks(index)
  if(tab!==1)return
  const ticket=seq, {id,revision,format}=row.value
  busy.value=true
  try{
    if(format==='DOCX'||format==='TXT'){
      const result=await cyberApi.docText(id,revision)
      if(ticket===seq) text.value=result.text
    }else{
      const file=await cyberApi.original(id,revision)
      if(ticket===seq) url.value=URL.createObjectURL(file)
    }
  }catch(e){if(ticket===seq)error.value=e.message}
  finally{if(ticket===seq)busy.value=false}
}
async function loadChunks(index){
  const ticket=++seq
  start.value=index;busy.value=true;error.value='';chunks.value=[]
  try{
    const result=await cyberApi.chunks(row.value.id,{revision:row.value.revision,page:Math.floor(index/3)+1,page_size:3})
    if(ticket!==seq)return
    total.value=result.count
    chunks.value=result.results
  }catch(e){if(ticket===seq)error.value=e.message}
  finally{if(ticket===seq)busy.value=false}
}
async function download(){
  const doc=row.value
  downloading.value=true
  try{
    const file=await cyberApi.original(doc.id,doc.revision)
    const a=document.createElement('a')
    a.href=URL.createObjectURL(file);a.download=doc.title+'.'+doc.format.toLowerCase()
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  }catch(e){error.value=e.message}
  finally{downloading.value=false}
}
</script>
