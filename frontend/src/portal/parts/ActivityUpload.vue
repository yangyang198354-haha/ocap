<template>
  <div class="materials">
    <el-upload :show-file-list="false" :http-request="upload" :disabled="busy" accept=".pdf,.jpg,.jpeg,.png,.docx,.xlsx">
      <el-button :loading="busy">上传附件</el-button>
    </el-upload>
    <small class="muted">相关附件 {{ files.length }} 份 · 图片、PDF、Word 或 Excel，单份最多 10 MB</small>
    <div v-for="(f,i) in files" :key="f.id" class="community-line">
      <span>{{ f.name }}</span><el-button link @click="files=files.filter((_,n)=>n!==i)">移除</el-button>
    </div>
  </div>
</template>
<script setup>
import { ElMessage } from 'element-plus'
import { attachmentApi } from '@/shared/api'
import { errorText } from '@/shared/format'
const props=defineProps({ purpose:String })
const files=defineModel({type:Array,required:true})
const busy=defineModel('busy',{type:Boolean,required:true})
async function upload({file}) {
  if (busy.value) return
  busy.value=true
  try {
    const added=await attachmentApi.upload(file,props.purpose)
    files.value=[...files.value,added]
  } catch(e) { ElMessage.error(errorText(e)) }
  finally { busy.value=false }
}
</script>
<style scoped>
.materials{margin:14px 0;display:grid;gap:6px;overflow-wrap:anywhere}
</style>
