<template>
  <section class="card admin-list" :aria-label="label" :aria-busy="loading">
    <div v-if="$slots.filters" class="admin-filters" role="search" :aria-label="label + '筛选'">
      <slot name="filters" />
    </div>
    <div v-if="error && !loading" class="list-feedback" role="alert">
      <span>{{ error }}</span>
      <el-button @click="$emit('retry')">重试</el-button>
    </div>
    <div v-else-if="loading" class="list-feedback" role="status">正在加载{{ label }}…</div>
    <div v-show="!loading && !error" class="list-results">
      <slot />
      <slot name="pagination" />
    </div>
  </section>
</template>

<script setup>
defineProps({
  label: { type: String, required: true },
  loading: Boolean,
  error: { type: String, default: '' }
})
defineEmits(['retry'])
</script>

<style scoped>
.admin-filters { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 16px }
.list-results { min-width: 0 }
.list-feedback { display: flex; align-items: center; justify-content: center; min-height: 140px; gap: 12px; color: var(--muted); overflow-wrap: anywhere }
.list-feedback[role=alert] { color: var(--danger) }
@container admin-main (max-width: 580px) {
  .admin-filters > :deep(.el-input), .admin-filters > :deep(.el-select) { flex: 1 1 145px }
}
</style>
