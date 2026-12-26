<template>
  <div class="admin-stat">
    <router-link :to="to">
      <span>{{ label }} ›</span>
      <strong :class="{ attention: attention && value > 0 }">{{ value ?? '—' }}</strong>
    </router-link>
    <button v-if="failed" type="button" class="retry" :aria-label="'重新加载' + label" @click="$emit('retry')">重新加载</button>
  </div>
</template>

<script setup>
defineProps({
  label: { type: String, required: true },
  to: { type: String, required: true },
  value: Number,
  failed: Boolean,
  attention: Boolean
})
defineEmits(['retry'])
</script>

<style scoped>
.admin-stat { background: var(--admin-tint); padding: clamp(10px, 1.4vw, 18px); border-radius: var(--admin-control); display: grid; align-content: center }
.admin-stat a { color: var(--text); font-size: 14px }
.admin-stat a:hover { color: var(--accent-text) }
strong { display: block; font-size: clamp(23px, 2.1vw, 32px); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; margin-top: 8px }
.attention { color: var(--warning) }
</style>
