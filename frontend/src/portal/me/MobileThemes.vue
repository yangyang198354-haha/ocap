<template>
  <div class="community-line">
    <small role="status">{{ switching ? '保存中…' : '点击卡片即可切换主题' }}</small>
    <el-button v-if="previous" :disabled="switching" @click="pick(previous,true)">撤销切换</el-button>
  </div>
  <div class="options" role="group" aria-label="主题外观">
    <button v-for="item in theme.list" :key="item.key" class="card choice" :data-theme-key="item.key"
      :aria-pressed="theme.current===item.key" :disabled="switching" @click="pick(item.key)">
      <span class="scene" aria-hidden="true">
        <img :src="images['../../../../miniprogram/static/me/'+item.key+'.jpg']" alt="">
        <img class="sample" :src="avatar" alt="">
        <span><i v-for="color in item.swatch" :key="color" :style="{background:color}" /></span>
      </span>
      <span class="community-line">{{ item.name }}<small v-if="theme.current===item.key">✓ 当前使用</small></span>
    </button>
  </div>
</template>
<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useThemeStore } from '@/theme/store'
import avatar from '../../../../miniprogram/static/me/avatar.svg'
const images = import.meta.glob('../../../../miniprogram/static/me/*.jpg',{eager:true,query:'?no-inline',import:'default'})
const theme = useThemeStore()
const switching = ref(false), previous = ref('')
async function pick(key,undo=false) {
  const before = theme.current
  if (switching.value || key===before) return
  switching.value=true
  try {
    await theme.select(key)
    previous.value=undo?'':before
  } catch {
    ElMessage.error('保存失败，已恢复原主题，请重试')
  } finally { switching.value=false }
}
</script>
<style scoped>
.options { display:grid; gap:12px; margin-top:10px }
.options .choice { margin:0 }
.choice { padding:0; overflow:hidden; font:inherit; font-weight:600; color:var(--text); cursor:pointer }
.choice[aria-pressed=true] { border-color:var(--accent); box-shadow:inset 0 0 0 1px var(--accent) }
.choice small { color:var(--success) }
.choice .community-line { padding:12px 16px }
.scene { position:relative; height:clamp(80px,24vw,124px); display:flex; align-items:center; gap:16px; padding:0 20px }
.scene > img:first-child { position:absolute; inset:0; width:100%; height:100%; object-fit:cover }
.sample,.scene span { position:relative }
.sample { width:48px; border-radius:50% }
i { display:block; height:7px; margin:6px 0; width:80px; border-radius:6px }
i:nth-child(even) { width:56px }
</style>
