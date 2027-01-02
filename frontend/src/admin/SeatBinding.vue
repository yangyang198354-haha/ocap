<template>
  <span class="binding" :class="stateOf(row)">{{ bindLabels[stateOf(row)] }}</span>
</template>
<script setup>
import { bindLabels, stateOf } from './seats'
defineProps({ row: { type: Object, required: true } })
</script>
<style scoped>
.binding { display:inline-flex; align-items:center; gap:5px; border-radius:var(--radius-sm); padding:4px 8px; font-size:12px; line-height:1.5; font-weight:600; white-space:nowrap; color:var(--success); background:var(--success-bg); }
.binding::before { content:""; width:6px; height:6px; background:currentColor; border-radius:50%; }
.PENDING_BIND { background:var(--warning-bg); color:var(--warning); }
.CONFLICT { color:var(--danger); background:var(--danger-bg); }
</style>
