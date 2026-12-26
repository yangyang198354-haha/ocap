<template>
  <span class="admin-status" :class="tone"><slot /></span>
</template>

<script setup>
defineProps({
  tone: {
    type: String,
    default: 'neutral',
    validator: value => ['neutral', 'success', 'warning', 'danger', 'info'].includes(value)
  }
})
</script>

<style scoped>
.admin-status {
  display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
  --status-bg: color-mix(in srgb, currentColor 10%, transparent);
  color: var(--muted); background: var(--status-bg);
  border-radius: var(--admin-control); padding: 3px 8px; font-size: 12px; line-height: 1.6;
}
.admin-status::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.success { color: var(--success) }
.warning { color: var(--warning) }
.danger { color: var(--danger) }
.info { color: var(--accent-text) }
</style>
