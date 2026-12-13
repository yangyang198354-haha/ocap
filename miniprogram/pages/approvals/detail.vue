<template>
  <ThemeRoot>
    <ApprovalContent v-if="id" :instance-id="id" :action="action" />
    <view v-else class="card muted">审批过程加载失败</view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ApprovalContent from '@/components/ApprovalContent.vue'

const id = ref(null)
const action = ref('')
onLoad(query => {
  id.value = Number(query?.id) || null
  action.value = query?.action || ''
})
</script>
