<template>
  <view class="sheet-mask" @click.self="cancel" @touchmove.stop.prevent>
    <view class="sheet-panel" role="dialog" :aria-label="title" @click.stop>
      <view class="sheet-handle" />
      <view class="sheet-head" :class="{ 'sheet-overview': doneOnly }">
        <view v-if="doneOnly" class="sheet-action" />
        <view v-else class="sheet-action" role="button" @click="cancel">取消</view>
        <text>{{ title }}</text>
        <view class="sheet-action sheet-done" @click="confirm && !busy && $emit('confirm')">
          {{ confirm ? (busy ? '保存中' : '完成') : '' }}
        </view>
      </view>
      <slot />
    </view>
  </view>
</template>

<script setup>
const props = defineProps({ title: String, confirm: Boolean, busy: Boolean, doneOnly: Boolean })
const emit = defineEmits(['close', 'confirm'])
function cancel() {
  if (!props.busy) emit('close')
}
</script>

<style scoped>
.sheet-mask { position: fixed; inset: 0; z-index: 60; display: flex; align-items: flex-end; background: var(--dialog-backdrop); }
.sheet-panel { width: 100%; padding-bottom: calc(24rpx + env(safe-area-inset-bottom)); background: var(--overlay); color: var(--text); border-radius: var(--radius-lg) var(--radius-lg) 0 0; }
.sheet-handle { width: 72rpx; height: 8rpx; margin: 18rpx auto 0; background: var(--line); border-radius: 8rpx; }
.sheet-head { display: flex; align-items: center; justify-content: space-between; font-size: 32rpx; font-weight: 600; border-bottom: 1px solid var(--line); }
.sheet-action { width: 132rpx; text-align: center; line-height: 100rpx; font-size: 30rpx; color: var(--muted); font-weight: 400; }
.sheet-done { color: var(--accent-text); font-weight: 600; }
.sheet-overview { margin-bottom: 24rpx; }
</style>
