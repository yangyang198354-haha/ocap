<template>
  <div class="top-themes" role="group" aria-label="界面风格">
    <button v-for="item in options" :key="item.key" type="button" :disabled="saving"
            :aria-pressed="item.key === store.current" :title="item.name" :aria-label="item.name"
            :data-top-theme="item.key" @click="pick(item.key)">
      <i class="theme-swatch" aria-hidden="true" :style="{ background: 'linear-gradient(125deg,' + item.swatch[0] + ' 45%,' + item.swatch[1] + ' 55%)' }" />
      <span>{{ item.name }}</span>
    </button>
  </div>
  <el-dropdown :persistent="false" class="compact-themes" trigger="click" @command="pick">
    <button type="button" aria-label="切换界面风格" class="theme-trigger">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
        <path d="M12 2a10 10 0 1 0 0 20q3 0 2-3t3-3q5 0 5-5a10 9 0 0 0-10-9Z"/>
        <path stroke-linecap="round" stroke-width="3" d="M7 9h.1m4-3h.1m4 2h.1M6 14h.1"/>
      </svg>
    </button>
    <template #dropdown>
      <el-dropdown-menu>
        <el-dropdown-item v-for="item in options" :key="item.key" :command="item.key" :disabled="saving || store.current === item.key">{{ item.name }}</el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>
<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
const props = defineProps({ admin: Boolean })
const store = props.admin ? useAdminThemeStore() : useThemeStore()
const options = ['terminal','neon','bento'].map(key => store.list.find(t => t.key === key)).filter(Boolean)
const saving = ref(false)
async function pick(key) {
  if (saving.value || key === store.current) return
  saving.value = true
  try { await store.select(key) }
  catch { ElMessage.error('保存失败，已恢复原风格，请稍后重试') }
  finally { saving.value = false }
}
</script>
<style scoped>
.top-themes { display:flex; padding:3px; border:1px solid var(--line); background:var(--surface); border-radius:var(--switch-radius,28px); flex:none }
.top-themes button { border:0; padding:7px 12px; display:flex; gap:7px; align-items:center; justify-content:center; font:inherit; color:var(--muted); background:none; cursor:pointer; font-size:13px; border-radius:inherit }
.top-themes button:is(:hover,[aria-pressed=true]) { color:var(--accent-text); background:var(--tint); box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--accent) 25%,transparent) }
.top-themes i { width:12px; height:12px; border-radius:50% }
@media(max-width:1180px) {
  .top-themes span { display:none }
  .top-themes button { padding:9px }
}
.compact-themes.el-dropdown { display:none }
.theme-trigger { color:var(--text); cursor:pointer; padding:4px; background:transparent; border:0; display:flex; align-items:center; min-height:var(--hit-min) }
@media(max-width:540px) {
  .top-themes { display:none }
  .compact-themes.el-dropdown { display:flex }
}
</style>
