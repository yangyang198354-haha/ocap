<template>
  <section class="matter">
    <div class="community-line">
      <strong>{{ title }}</strong>
      <el-button v-if="long" link type="primary" :aria-expanded="expanded" @click="expanded=!expanded">
        {{ expanded ? '收起全文' : '展开全文' }}
      </el-button>
    </div>
    <p :class="{ excerpt: long && !expanded }">{{ text || '暂无补充说明' }}</p>
    <div v-if="files.length" class="materials">
      <strong>相关附件</strong> <small class="muted">{{ files.length }} 份</small>
      <button v-for="(file,i) in files" :key="file.id" class="file" @click="preview(i)">
        <span>{{ file.name }}</span><span>预览 ›</span>
      </button>
    </div>
    <el-drawer v-model="open" :title="files[index]?.name" size="min(94vw,760px)" destroy-on-close
      append-to-body @close="release">
      <div class="community-line">
        <el-button :disabled="!index" @click="preview(index-1)">上一个</el-button>
        <span>{{ index+1 }} / {{ files.length }}</span>
        <el-button :disabled="index+1>=files.length" @click="preview(index+1)">下一个</el-button>
        <a v-if="url" :href="url" :download="files[index]?.name">下载附件</a>
      </div>
      <p v-if="loading" role="status">正在加载附件…</p>
      <p v-else-if="error" role="alert">{{ error }} <el-button @click="preview(index)">重试</el-button></p>
      <template v-else-if="url">
        <template v-if="mime.startsWith('image/')">
          <div class="row">
            <el-button aria-label="缩小" :disabled="zoom<=50" @click="zoom-=25">−</el-button>
            <el-button @click="zoom=100">{{ zoom }}%</el-button>
            <el-button aria-label="放大" :disabled="zoom>=300" @click="zoom+=25">＋</el-button>
          </div>
          <div class="photo"><img :src="url" :alt="files[index]?.name" :style="{width:zoom+'%'}" /></div>
        </template>
        <iframe v-else-if="mime==='application/pdf'" :src="url" title="附件预览" />
        <p v-else>此文件请下载后查看。</p>
      </template>
    </el-drawer>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { attachmentApi } from '@/shared/api'
import { errorText } from '@/shared/format'

const props = defineProps({ title:String, text:String, files:{ type:Array, default:()=>[] } })
const long = computed(() => props.text?.length > 72 || props.text?.includes('\n'))
const expanded=ref(false), open=ref(false), loading=ref(false), error=ref('')
const index=ref(0), url=ref(''), mime=ref(''), zoom=ref(100)
let version=0
function release() {
  version++
  if (url.value) URL.revokeObjectURL(url.value)
  url.value=''
}
async function preview(i) {
  release()
  const seq=version
  index.value=i
  zoom.value=100
  loading.value=open.value=true
  error.value=''
  try {
    const blob=await attachmentApi.download(props.files[i].id)
    if (seq!==version) return
    mime.value=['image/jpeg','image/png','application/pdf'].includes(blob.type) ? blob.type : 'application/octet-stream'
    url.value=URL.createObjectURL(new Blob([blob],{type:mime.value}))
  } catch (e) {
    if (seq===version) error.value=errorText(e) || '附件加载失败'
  } finally {
    if (seq===version) loading.value=false
  }
}
onBeforeUnmount(release)
</script>

<style scoped>
.matter{margin:18px 0;min-width:0}
.matter strong{border-left:3px solid var(--accent);padding-left:9px}
.matter p{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.85;margin:10px 0}
.excerpt{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.materials{border-top:1px solid var(--line);margin-top:14px;padding-top:14px}
.file{cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;padding:12px 0;background:none;color:inherit;border:0;text-align:left;font:inherit;overflow-wrap:anywhere}
.file span:last-child{flex:none;color:var(--accent-text,var(--accent))}
.file:hover{background:var(--tint)}
.photo,iframe{width:100%;max-height:70vh;overflow:auto;margin-top:12px}
.photo img{max-width:none}
iframe{height:70vh;border:0}
</style>
