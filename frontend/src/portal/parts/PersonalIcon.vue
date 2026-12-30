<template>
  <svg v-if="name === 'parking'" class="personal-icon" viewBox="0 0 24 24" fill="none"
       stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true">
    <path d="M3 10l3-6h12l3 6v8H3zM3 10h18M6 13v2m12-2v2M5 18v3m14-3v3" />
  </svg>
  <img v-else class="personal-icon" :src="src" alt="" />
</template>

<script setup>
import { computed } from 'vue'
import { useThemeStore } from '@/theme/store'

const props = defineProps({ name: { type: String, required: true } })
const theme = useThemeStore()
const icons = import.meta.glob('../../../../miniprogram/static/me/*-*.svg', {
  eager: true, query: '?no-inline', import: 'default'
})
const menuIcons = {
  'me.units': 'home', 'me.appeal': 'verify', 'me.applications': 'people',
  'me.profile': 'user', 'me.settings': 'paint', 'me.privacy': 'lock'
}
const src = computed(() => icons[`../../../../miniprogram/static/me/${theme.current}-${menuIcons[props.name] || props.name}.svg`])
</script>

<style scoped>
:where(.personal-icon) { width:24px; height:24px; flex:none; object-fit:contain; color:var(--accent-text) }
</style>
