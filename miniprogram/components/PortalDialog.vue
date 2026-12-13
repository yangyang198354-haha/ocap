<template>
  <view v-show="open" class="portal-dialog" role="dialog" aria-modal="true" :aria-label="label">
    <view class="portal-dialog-backdrop" @click="$emit('close')" />
    <view class="portal-dialog-panel">
      <slot />
    </view>
  </view>
</template>

<script setup>
defineProps({ open: Boolean, label: { type: String, required: true } })
defineEmits(['close'])
</script>

<style scoped>
.portal-dialog { position: fixed; inset: 0; z-index: 40; display: flex; align-items: center; justify-content: center; padding-bottom: env(safe-area-inset-bottom); }
.portal-dialog-backdrop { position: absolute; inset: 0; background: var(--dialog-backdrop); }
.portal-dialog-panel { position: relative; width: 92%; max-height: 82vh; overflow-y: auto; overscroll-behavior: contain; border-radius: var(--radius-lg); background: var(--surface); }
</style>
