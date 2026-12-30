<template>
  <el-button v-if="error" @click="$emit('load',!!count)">{{ error }} · 重试</el-button>
  <small v-else-if="loading" class="work-end" role="status">正在加载…</small>
  <el-button v-else-if="count<total" @click="$emit('load',true)">加载更多 · {{ count }} / {{ total }}</el-button>
  <small v-else class="work-end">{{ count?'共 '+total+' 条':empty }}</small>
</template>
<script setup>
defineProps({ loading:Boolean, error:String, count:Number, total:Number, empty:{ type:String,default:'暂无记录' } })
defineEmits(['load'])
</script>
