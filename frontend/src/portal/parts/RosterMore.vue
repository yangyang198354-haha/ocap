<template>
  <p v-if="roster.loading" role="status">正在加载名单…</p>
  <p v-else-if="roster.failed" role="alert">加载失败 <el-button @click="emit('more')">重试</el-button></p>
  <button v-else-if="roster.more" ref="more" class="roster-more" @click="emit('more')">加载更多</button>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({ roster: Object })
const emit = defineEmits(['more'])
const more = ref(null)
watch([more, () => props.roster.rows.length], ([button], _, cleanup) => {
  if (!button || typeof IntersectionObserver === 'undefined') return
  let active = true
  const observer = new IntersectionObserver(entries => {
    if (!active || !entries.some(entry => entry.isIntersecting)) return
    active = false
    emit('more')
  }, { rootMargin: '0px 0px 80px' })
  observer.observe(button)
  cleanup(() => { active = false; observer.disconnect() })
}, { flush: 'post' })
</script>

<style scoped>
.roster-more { display:block; margin:8px auto; padding:8px; border:0; background:none; color:var(--accent-text,var(--accent)); cursor:pointer }
</style>
