<template>
  <section v-loading="busy" class="personal-stack">
    <p v-if="error" role="alert">{{ error }} <el-button @click="load(!!doc)">重试</el-button></p>
    <template v-if="doc">
      <div class="community-line"><h2>{{ doc.title }}</h2><el-tag>{{ doc.type_label }}</el-tag></div>
      <div class="document-fields">
        <div v-for="[key,value] in doc.fields" :key="key">
          <small>{{ key }}</small><strong>{{ value || '—' }}</strong>
        </div>
      </div>
      <div v-if="doc.attachments?.length" class="row">
        <el-button v-for="a in doc.attachments" :key="a.id" @click="preview(a)">{{ a.name }}</el-button>
      </div>
      <div v-for="(line,i) in doc.details" :key="i" class="row list-item">
        <span v-for="[key,value] in line" :key="key"><small>{{ key }}</small> {{ value || '—' }}</span>
      </div>
      <el-button v-if="doc.details?.length < doc.detail_count" @click="load(true)">继续查看明细</el-button>
    </template>
    <el-dialog v-model="visible" append-to-body title="附件预览" width="min(92vw,900px)" @closed="release">
      <iframe v-if="pdf" :src="url" title="PDF 凭证" />
      <img v-else :src="url" alt="申请附件" />
    </el-dialog>
  </section>
</template>
<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { approvalApi, attachmentApi } from '@/shared/api'
import { errorText } from '@/shared/format'
const props=defineProps({initial:Object,id:{type:Number,required:true}})
const emit=defineEmits(['available'])
const busy=ref(false), error=ref(''), doc=ref(props.initial || null), visible=ref(false), url=ref(''), pdf=ref(false)
let disposed=false
async function load(more=false) {
  if(busy.value) return
  busy.value=true
  error.value=''
  emit('available',false)
  try {
    const data=await approvalApi.document(props.id, more===true ? doc.value.details.length : 0)
    if(more===true) doc.value.details.push(...data.document.details)
    else doc.value=data.document
    emit('available',!!doc.value)
  } catch(e) { error.value=errorText(e) }
  finally { busy.value=false }
}
function release() {
  if(url.value) URL.revokeObjectURL(url.value)
  url.value=''
}
async function preview(file) {
  if(busy.value) return
  busy.value=true
  try {
    const blob=await attachmentApi.download(file.id)
    if(disposed) return
    pdf.value=file.content_type==='application/pdf'
    if(!pdf.value && !file.content_type?.startsWith('image/')) return ElMessage.warning('暂不支持此附件类型')
    url.value=URL.createObjectURL(new Blob([blob],{type:pdf.value?'application/pdf':file.content_type}))
    visible.value=true
  } catch(e) { ElMessage.error(errorText(e)) }
  finally { busy.value=false }
}
onBeforeUnmount(()=>{ disposed=true;release() })
onMounted(()=>{ if(!props.initial) load() })
</script>
<style scoped>
.document-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;padding:16px;background:var(--glass);border-radius:var(--radius-sm)}
.document-fields strong{display:block;margin-top:6px}
section{overflow-wrap:anywhere}
small{color:var(--muted)}
iframe,img{display:block;width:100%;height:68vh;object-fit:contain;border:0}
</style>
