<template>
  <section class="kb-stack kb-panel kb-pad">
    <div class="kb-line">
      <h2>切片规则</h2>
      <el-tag v-if="items.length">识别到 {{ chapters }} 章 · {{ items.length }} 段</el-tag>
    </div>
    <p v-if="doc.state!=='READY'" class="kb-hint">请等待资料处理完成，再预览和发布切片。</p>
    <template v-else>
      <div class="kb-line">
        <div class="kb-row">
          <el-button v-for="(label,k) in labels" :key="k" :type="mode===k?'primary':'default'" :disabled="busy||loading" @click="change(k)">{{ label }}</el-button>
        </div>
        <small>按原文位置保留出处，超出 800 字自动分段。</small>
      </div>
      <p role="alert" v-if="error">{{ error }}</p>
      <div class="kb-split" v-loading="loading">
        <aside>
          <input type="search" placeholder="定位条号或正文" aria-label="定位条号或正文" v-model="filter">
          <template v-for="(item,i) in visible" :key="item.id">
            <h3 v-if="!i||visible[i-1].chapter!==item.chapter">{{ item.chapter||'正文' }}</h3>
            <button :class="['kb-path',{current:item.id===focus}]" @click="focus=item.id">
              {{ item.label }} {{ item.text.replace(item.label,'').trim().slice(0,10) }} {{ skip.includes(item.id)?'· 排除':'' }}
            </button>
          </template>
          <small v-if="!visible.length">无匹配内容</small>
        </aside>
        <div v-if="active" class="kb-stack kb-pad">
          <div class="kb-line"><b>{{ active.chapter }}　{{ active.label }}</b><small>原文 · {{ active.locator }}</small></div>
          <div class="kb-text">{{ active.text }}</div>
          <div class="kb-line">
            <b>切片预览</b>
            <div class="kb-row">
              <button v-if="selected.length" class="kb-link" :disabled="loading||busy" @click="toggle(cut)">
                {{ split?'合并款项':'按款拆分' }}
              </button>
              <button class="kb-link" :disabled="loading||busy" @click="toggle(skip)">{{ skip.includes(focus)?'重新纳入':'排除此条' }}</button>
            </div>
          </div>
          <article v-for="part in selected" :key="part.number" class="kb-record matched">
            <div class="kb-line"><el-tag>切片 {{ part.number }}</el-tag><small>{{ part.text.length }} 字 · {{ part.locator }}</small></div>
            <div class="kb-text">{{ part.text }}</div>
          </article>
          <small v-if="!selected.length&&!loading">已排除，发布后所有关联库将无法检索此段。</small>
        </div>
      </div>
      <div class="kb-line">
        <small>已发布 {{ doc.chunk_count }} 片 → 预览 {{ parts.length }} 片 · 排除 {{ skip.length }} 段</small>
        <div class="kb-row">
          <el-button :disabled="loading||busy" @click="reset">还原</el-button>
          <el-button :disabled="!active||!ready(doc)" @click="emit('test',active.text.slice(0,100))">测试已发布内容</el-button>
          <el-button type="primary" :disabled="!token||!parts.length||loading||busy" @click="emit('publish',{...config(),token})">发布切片</el-button>
        </div>
      </div>
    </template>
  </section>
</template>
<script setup>
import {computed,ref,watch} from 'vue'
import {cyberApi} from '@/shared/api'
import {ready} from './kbWorkspace'
const props=defineProps({doc:Object,busy:Boolean})
const emit=defineEmits(['publish','test'])
const labels={article:'按条款',chapter:'按章节',paragraph:'按款项'}
const mode=ref('article'),skip=ref([]),cut=ref([]),focus=ref(''),filter=ref('')
const items=ref([]),parts=ref([]),loading=ref(false),error=ref(''),token=ref('')
const visible=computed(()=>items.value.filter(x=>(x.chapter+x.text).includes(filter.value.trim())))
const active=computed(()=>items.value.find(x=>x.id===focus.value))
const split=computed(()=>(mode.value==='paragraph')!==cut.value.includes(focus.value))
const chapters=computed(()=>new Set(items.value.map(x=>x.chapter.split(' / ')[0]).filter(Boolean)).size)
const selected=computed(()=>parts.value.filter(x=>x.ids.includes(focus.value)))
const config=()=>({mode:mode.value,skip:[...skip.value],cut:[...cut.value]})
let seq=0
async function preview(){
  const request=++seq
  token.value='';error.value='';parts.value=[]
  if(props.doc.state!=='READY')return
  loading.value=true
  try{
    const data=await cyberApi.govern(props.doc.id,{action:'preview',expected_version:props.doc.version,...config()})
    if(request!==seq)return
    items.value=data.sections
    if(!active.value)focus.value=data.sections[0]?.id
    parts.value=data.chunks.map((part,i)=>({...part,number:i+1}))
    token.value=data.token
  }catch(e){if(request===seq)error.value=e.message}
  finally{if(request===seq)loading.value=false}
}
function toggle(list){
  const i=list.indexOf(focus.value)
  if(i===-1)list.push(focus.value)
  else list.splice(i,1)
  preview()
}
function change(k){mode.value=k;cut.value=[];preview()}
function reset(){
  const s=props.doc.slicing||{}
  mode.value=s.mode||'article';skip.value=[...(s.skip||[])];cut.value=[...(s.cut||[])]
  preview()
}
watch([()=>props.doc.version,()=>props.doc.state],reset,{immediate:true})
</script>
