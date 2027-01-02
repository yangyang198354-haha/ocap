<template>
  <span class="membership-role" :class="role">{{ ROLE_LABELS[role] || role }}</span>
</template>

<script setup>
import { ROLE_LABELS } from '@/shared/labels'
defineProps({ role: String })
</script>

<style scoped>
.membership-role { display:inline-flex; align-items:center; gap:5px; flex:none; white-space:nowrap; background:var(--glass); color:var(--muted); border-radius:var(--radius-sm); padding:4px 8px; font-size:12px; font-weight:600; line-height:1.5; }
.membership-role::before { content:""; width:6px; height:6px; background:currentColor; border-radius:50%; }
.HEAD { color:var(--accent-text); background:var(--tint); }
.OWNER { color:var(--success); background:var(--success-bg); }
</style>
