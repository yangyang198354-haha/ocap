<template>
  <view class="row">
    <picker mode="date" :value="date" @change="$emit('update:date', $event.detail.value)">
      <view class="field">{{ date || '截止日期' }}</view>
    </picker>
    <picker mode="time" :value="time" @change="$emit('update:time', $event.detail.value)">
      <view class="field">{{ time || '截止时间' }}</view>
    </picker>
  </view>
</template>

<script setup>
defineProps({ date: String, time: String })
defineEmits(['update:date', 'update:time'])
</script>
