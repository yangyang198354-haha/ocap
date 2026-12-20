<template>
  <view class="ui-state" role="status">
    <view>{{ loading ? '正在加载…' : error || message }}</view>
    <button v-if="!loading && (error || action)" class="wb-button small" @click="$emit('retry')">{{ error ? '重试' : action }}</button>
  </view>
</template>
<script setup>
defineProps({ loading:Boolean, error:String, message:String, action:String })
defineEmits(['retry'])
</script>
