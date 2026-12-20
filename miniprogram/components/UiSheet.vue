<template>
  <view class="ui-veil" @click="close" @touchmove.stop>
    <view class="ui-sheet" role="dialog" :aria-label="title" @click.stop>
      <view class="ui-between">
        <text class="wb-title">{{ title }}</text>
        <button class="ui-close" aria-label="关闭" :disabled="busy" @click="close">×</button>
      </view>
      <slot />
    </view>
  </view>
</template>
<script setup>
const props = defineProps({ title: String, busy: Boolean })
const emit = defineEmits(['close'])
function close() { if (!props.busy) emit('close') }
</script>
