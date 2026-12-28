<template>
  <view>
    <view v-for="(file,i) in files" :key="file.id" class="wb-pair">
      <text class="wb-link" @click="previewFile(file)">{{ file.name || '附件 ' + (i+1) }} ›</text>
      <text v-if="!readonly && file.tempPath && !disabled" class="wb-link" @click="$emit('remove', i)">移除</text>
    </view>
    <view v-if="!readonly" class="wb-grid">
      <button class="wb-button small" :disabled="disabled" @click="photo">＋ 拍照</button>
      <button class="wb-button small" :disabled="disabled" @click="choose">微信文件</button>
    </view>
  </view>
</template>
<script setup>
import { api } from '@/utils/api'
import { previewFile, toast } from '@/utils/workbench'
const props = defineProps({ files: Array, purpose: String, disabled: Boolean, readonly: Boolean })
const emit = defineEmits(['remove', 'add', 'busy'])
function photo() {
  uni.chooseImage({ count: 1, sourceType: ['camera','album'], success: res => upload(res.tempFilePaths[0]) })
}
function choose() {
  if (!uni.chooseMessageFile) return photo()
  uni.chooseMessageFile({ count: 1, type: 'file', extension: ['POLL','RESOLUTION'].includes(props.purpose)
    ? ['jpg','jpeg','png','pdf','docx','xlsx'] : ['jpg','jpeg','png','pdf'],
    success: res => upload(res.tempFiles[0]?.path) })
}
async function upload(path) {
  if (!path || props.disabled) return
  emit('busy', true)
  try { emit('add', { ...await api.upload(path, props.purpose), tempPath: path }) }
  catch (e) { toast(e.message) }
  finally { emit('busy', false) }
}
</script>
