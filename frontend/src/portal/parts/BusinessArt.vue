<template>
  <svg v-if="name === 'settle'" class="business-art" viewBox="0 0 40 40" fill="none" stroke="currentColor"
       stroke-width="2.45" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
    <path d="M7 6H28L31 9V19M7 6V34L12 31L17 34L20 32" fill="currentColor" fill-opacity=".1" />
    <path d="M12 13H24M12 19H16M12 25H16" />
    <circle cx="28" cy="27" r="9" fill="currentColor" fill-opacity=".14" />
    <path d="M24 27l3 3 5-6" />
  </svg>
  <img v-else class="business-art" :src="icons[`../../../../miniprogram/static/dashboard/${theme.current}-${name}.svg`]" alt="" />
</template>

<script setup>
import { useThemeStore } from '@/theme/store'

defineProps({ name: { type: String, required: true } })
const theme = useThemeStore()
// 只打包资源地址，浏览器按当前主题和页面请求图标。
const icons = import.meta.glob('../../../../miniprogram/static/dashboard/*-*.svg', {
  eager: true, query: '?no-inline', import: 'default'
})
</script>

<style scoped>
.business-art { display:block; flex:none; object-fit:contain; color:var(--accent-text); pointer-events:none }
</style>
