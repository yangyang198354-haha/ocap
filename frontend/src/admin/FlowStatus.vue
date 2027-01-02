<template>
  <span class="flow-status" :class="{on:active}">{{ active ? '已启用' : '已停用' }}</span>
</template>
<script setup>
defineProps({ active: Boolean })
</script>
<style scoped>
.flow-status { display:inline-flex; gap:5px; align-items:center; padding:4px 9px; font-size:12px; font-weight:600; line-height:1.5; white-space:nowrap; border-radius:var(--radius-sm); background:var(--glass); color:var(--muted); }
.flow-status::before { content:""; width:6px; height:6px; background:currentColor; border-radius:50%; }
.on { color:var(--success); background:var(--success-bg); }
</style>
