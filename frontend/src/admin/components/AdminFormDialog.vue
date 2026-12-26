<template>
  <el-dialog v-model="visible" :title="title" :width="width" :close-on-click-modal="false"
             :close-on-press-escape="!saving" :show-close="!saving" @closed="$emit('closed')">
    <el-form label-position="top" :disabled="saving" :aria-busy="saving" @submit.prevent="submit">
      <slot />
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    </el-form>
    <template #footer>
      <el-button :disabled="saving" @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submit">{{ saving ? '保存中…' : confirmText }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
const visible = defineModel({ type: Boolean, required: true })
const props = defineProps({
  title: { type: String, required: true },
  width: { type: String, default: '460px' },
  confirmText: { type: String, default: '保存' },
  saving: Boolean,
  error: { type: String, default: '' }
})
const emit = defineEmits(['submit', 'closed'])
function submit() {
  if (!props.saving) emit('submit')
}
</script>

<style scoped>
.form-error { color: var(--danger); overflow-wrap: anywhere; margin: 8px 0 0 }
</style>
