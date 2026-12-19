<template>
  <image v-if="path" class="res-portrait" :src="path" mode="aspectFill" @error="path=''" />
  <view v-else class="res-portrait res-letter">{{ initial }}</view>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { getToken, mediaUrl } from '@/utils/http'

defineOptions({ options: { virtualHost: true } })
const props = defineProps({ person: Object })
const path = ref('')
const initial = computed(() => Array.from(props.person?.display_name || props.person?.nickname || '邻')[0])
watch(() => props.person?.avatar_url, (source, _, cleanup) => {
  path.value = ''
  if (!source) return
  if (/^https:\/\//i.test(source)) { path.value = source; return }
  if (!/^\/api\/v1\/attachments\/[\w-]+\/download$/.test(source)) return
  const token = getToken()
  if (!token) return
  let current = true
  const task = uni.downloadFile?.({
    url: mediaUrl(source), header: { Authorization: 'Bearer ' + token },
    success: res => {
      if (current && res.statusCode === 200 && token === getToken()) path.value = res.tempFilePath
    }
  })
  cleanup(() => { current = false; task?.abort?.() })
}, { immediate: true })
</script>
