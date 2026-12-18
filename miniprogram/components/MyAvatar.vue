<template>
  <image class="portrait" :src="local || '/static/me/avatar.svg'" mode="aspectFill" @error="local = ''" />
</template>
<script setup>
import { ref, watch } from 'vue'
import { apiUrl, getToken } from '@/utils/http'
const props = defineProps({ src: String })
const local = ref('')
watch(() => props.src, (url, _, cleanup) => {
  local.value = ''
  // Only attach the token to same-API attachment downloads.
  if (!/^\/api\/v1\/attachments\/[\w-]+\/download$/.test(url || '')) return
  const task = uni.downloadFile({
    url: apiUrl(url.slice('/api/v1'.length)),
    header: { Authorization: 'Bearer ' + getToken() },
    success: res => { if (res.statusCode === 200 && props.src === url) local.value = res.tempFilePath }
  })
  cleanup(() => task?.abort())
}, { immediate: true })
</script>
<style scoped>
.portrait { display:block; width:112rpx; height:112rpx; border-radius:50%; border:5rpx solid var(--surface); }
</style>
