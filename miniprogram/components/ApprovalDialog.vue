<template>
  <PortalDialog v-if="target" open label="审批过程" @close="$emit('close')">
    <ApprovalContent :key="target.id" :instance-id="target.id" readonly />
    <button class="btn btn--secondary close-approval" @click="$emit('close')">关闭</button>
  </PortalDialog>
</template>

<script setup>
import PortalDialog from './PortalDialog.vue'
import ApprovalContent from './ApprovalContent.vue'
defineProps({ target: { type: Object, default: null } })
defineEmits(['close'])
</script>

<style scoped>
.close-approval { margin: 12px; }
</style>
