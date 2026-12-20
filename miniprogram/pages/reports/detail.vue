<template>
  <ThemeRoot>
    <ReportContent v-if="id" :report-id="id" :account-id="accountId" :initial-mask="masked" />
    <view v-else class="card muted">报表不存在或暂时无法查看</view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ReportContent from './ReportContent.vue'

const masked = ref(false)
const id = ref('')
const accountId = ref(null)
onLoad(query => {
  masked.value = query?.masked === '1'
  id.value = query?.id || ''
  accountId.value = query?.account_id || null
})
</script>
