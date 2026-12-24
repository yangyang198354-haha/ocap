<template>
  <canvas type="2d" class="cyber-orb" :class="{ 'is-avatar': small, 'is-charging': charging }" :data-state="state" aria-hidden="true" @click.stop="charging && charge()" />
</template>

<script setup>
import { getCurrentInstance, onBeforeUnmount, onMounted, watch } from 'vue'
import { useThemeStore } from '@/store/theme'
import { createCyberMotion, cyberPixelRatio } from '../../../shared/cyberMotion.mjs'

const props = defineProps({
  small: Boolean, still: Boolean, paused: Boolean, charging: Boolean, state: { type: String, default: 'idle' }
})
const theme = useThemeStore()
const instance = getCurrentInstance()
let motion, disposed = false

function refresh() {
  if (props.paused) motion?.stop()
  else motion?.update(theme.current, props.state, !props.still)
}

function charge() { motion?.charge() }
defineExpose({ charge })

onMounted(() => {
  if (!uni.createSelectorQuery) return
  uni.createSelectorQuery().in(instance.proxy).select('.cyber-orb')
    .fields({ node: true, size: true }).exec(([rect]) => {
      if (disposed || !rect?.node) return
      const dpr = uni.getWindowInfo?.()?.pixelRatio || 2
      const ratio = props.small ? Math.min(3, dpr * 1.5) : cyberPixelRatio(dpr)
      const canvas = rect.node
      canvas.width = Math.round(rect.width * ratio)
      canvas.height = Math.round(rect.height * ratio)
      motion = createCyberMotion(canvas, props.small, { mobile: true })
      refresh()
    })
})
watch(() => [theme.current, props.state, props.still, props.paused], refresh)
onBeforeUnmount(() => {
  disposed = true
  motion?.stop()
})
</script>

<style scoped>
.cyber-orb { display:block; width:min(92vw,50vh); height:min(48vw,26vh); margin:auto; }
.is-avatar { width:96px; height:64px; margin:0; }
@media (max-height:700px) {
  .cyber-orb:not(.is-avatar) { width:min(90vw,41vh); height:min(47vw,22vh); }
}
.cyber-orb.is-charging { width:min(94vw,60vh); height:min(50vw,32vh); }
</style>
