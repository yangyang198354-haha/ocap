<template>
  <view>
    <view v-for="(file,i) in files" :key="file.id" class="wb-pair">
      <text class="wb-link" @click="previewFile(file)">{{ file.name || '附件 ' + (i+1) }} ›</text>
      <text v-if="!readonly && file.tempPath && !disabled" class="wb-link" @click="$emit('remove', i)">移除</text>
    </view>
    <view v-if="!readonly" class="wb-note">选择后将立即上传附件</view>
    <view v-if="!readonly" class="wb-grid">
      <button class="wb-button small" :disabled="disabled" @click="photo">拍照或选图</button>
      <button class="wb-button small" :disabled="disabled" @click="choose">微信文件</button>
    </view>
  </view>
</template>
<script setup>
import { chooseChatFile, showFailure } from '@/utils/permissions'
import { extensionOf, imageExtension } from '@/utils/localFiles'
import { api, getToken } from '@/utils/api'
import { previewFile, toast } from '@/utils/workbench'
const props = defineProps({ files: Array, purpose: String, disabled: Boolean, readonly: Boolean })
const emit = defineEmits(['remove', 'add', 'busy'])
async function photo() {
  if (typeof uni.chooseMedia !== 'function') return toast('当前环境不支持添加图片，请更新微信')
  const owner = getToken()
  try {
    const result = await uni.chooseMedia({ count: 1, mediaType: ['image'], sourceType: ['camera', 'album'], sizeType: ['compressed'] })
    const file = result?.tempFiles?.[0]
    if (!file?.tempFilePath) return toast('未获取到图片，请重新选择')
    if (file.size > 10 * 1024 * 1024) return toast('图片不能超过 10 MB')
    if (owner === getToken()) await upload(file.tempFilePath)
  } catch (error) { showFailure(error, 'photo', '选择图片失败，请重试') }
}
function choose() {
  const allowed = ['POLL', 'RESOLUTION'].includes(props.purpose)
    ? ['jpg','jpeg','png','pdf','docx','xlsx'] : ['jpg','jpeg','png','pdf']
  const owner = getToken()
  chooseChatFile(allowed, file => {
    if (owner !== getToken()) return
    const ext = extensionOf(file.name) || extensionOf(file.path)
    if (!allowed.includes(ext)) return toast('不支持此附件格式')
    upload(file.path, ext)
  })
}
async function upload(path, extension) {
  if (!path || props.disabled) return
  const owner = getToken()
  emit('busy', true)
  try {
    const ext = extension || await imageExtension(path)
    if (owner !== getToken()) return
    const uploaded = await api.upload(path, props.purpose, ext)
    if (owner === getToken()) emit('add', { ...uploaded, tempPath: path })
  }
  catch (e) { toast(e.message) }
  finally { emit('busy', false) }
}
</script>
