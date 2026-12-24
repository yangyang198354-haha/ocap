<template>
  <canvas ref="surface" class="cyber-orb" :class="{ 'is-avatar': small, 'is-sidebar': sidebar }" :data-state="state" aria-hidden="true" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { currentTheme, observeThemeChange } from '@/theme/apply'
import { createCyberMotion, cyberPixelRatio } from '../../../shared/cyberMotion.mjs'

const props = defineProps({ small: Boolean, sidebar: Boolean, still: Boolean, state: { type: String, default: 'idle' } })
const surface = ref(null)
let motion, sizeObserver, stopThemeObserver, reduced

function refresh() {
  const canvas = surface.value
  if (!canvas || !canvas.clientWidth || !canvas.clientHeight || document.hidden) {
    motion?.stop()
    return
  }
  const compact = props.small || props.sidebar
  const ratio = compact ? Math.min(4, 2 * (window.devicePixelRatio || 1)) : cyberPixelRatio(window.devicePixelRatio)
  const width = Math.round(canvas.clientWidth * ratio)
  const height = Math.round(canvas.clientHeight * ratio)
  if (canvas.width !== width) canvas.width = width
  if (canvas.height !== height) canvas.height = height
  motion ??= createCyberMotion(canvas, compact, { web: true, sidebar: props.sidebar })
  motion.update(currentTheme(), props.state, !props.still && !reduced?.matches)
}

function charge() { motion?.charge() }
defineExpose({ charge })

watch(() => [props.state, props.still], refresh)
onMounted(() => {
  reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  reduced?.addEventListener?.('change', refresh)
  document.addEventListener('visibilitychange', refresh)
  stopThemeObserver = observeThemeChange(refresh)
  if (window.ResizeObserver) {
    sizeObserver = new ResizeObserver(refresh)
    sizeObserver.observe(surface.value)
  }
  refresh()
})
onBeforeUnmount(() => {
  motion?.stop()
  sizeObserver?.disconnect()
  stopThemeObserver?.()
  reduced?.removeEventListener?.('change', refresh)
  document.removeEventListener('visibilitychange', refresh)
})
</script>

<style scoped>
.cyber-orb { display:block; aspect-ratio:2 / 1; }
.cyber-orb:not(.is-avatar,.is-sidebar) { mask-image:linear-gradient(transparent,currentColor 12% 88%,transparent); }
.is-avatar { flex:none; width:112px; height:74px; }
@media(max-width:700px) { .is-avatar { width:92px; height:60px; } }
</style>
