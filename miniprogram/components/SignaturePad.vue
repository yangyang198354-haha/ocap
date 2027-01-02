<!-- MOD-SIG-06 / IFC-SIG-10：原生canvas手写姓名，规范化600×240笔画。 -->
<template>
  <view class="signature-pad">
    <canvas :id="canvasId" :canvas-id="canvasId" :disable-scroll="true" class="signature-canvas" :style="{ height: `${bounds.height}px` }"
            @touchstart="start" @touchmove.stop.prevent="move" @touchend="end" @touchcancel="end" />
    <view class="row"><text class="muted">请在框内手写本人姓名</text><button size="mini" :disabled="disabled" @click="clear">清空重写</button></view>
  </view>
</template>
<script setup>
import { getCurrentInstance, nextTick, onMounted, ref, watch } from 'vue'
const props = defineProps({ modelValue: { type: Object, default: null }, disabled: Boolean })
const emit = defineEmits(['update:modelValue'])
const instance = getCurrentInstance()
const canvasId = `signature-${instance.uid}`
let context = null, strokes = [], writing = false
const bounds = ref({ width: 280, height: 112, left: 0, top: 0 })
function redraw() {
  if (!context) return
  context.clearRect(0, 0, bounds.value.width, bounds.value.height)
  context.setFillStyle('white'); context.fillRect(0, 0, bounds.value.width, bounds.value.height)
  context.setStrokeStyle('black'); context.setLineWidth(2 * bounds.value.width / 600)
  context.setLineCap('round'); context.setLineJoin('round')
  for (const stroke of strokes) {
    if (!stroke.length) continue
    context.beginPath()
    context.moveTo(stroke[0][0] * bounds.value.width / 600, stroke[0][1] * bounds.value.height / 240)
    stroke.slice(1).forEach(p => context.lineTo(p[0] * bounds.value.width / 600, p[1] * bounds.value.height / 240))
    context.stroke()
  }
  context.draw()
}
function point(event) {
  const touch = event.touches?.[0] || event.changedTouches?.[0]
  if (!touch) return null
  const x = touch.x ?? (touch.clientX - bounds.value.left), y = touch.y ?? (touch.clientY - bounds.value.top)
  return [Math.max(0, Math.min(600, x * 600 / bounds.value.width)), Math.max(0, Math.min(240, y * 240 / bounds.value.height))]
}
function start(event) {
  if (props.disabled || strokes.length >= 100 || writing) return
  const p = point(event); if (!p) return
  strokes.push([p]); writing = true
}
function move(event) {
  if (!writing || props.disabled) return
  const stroke = strokes[strokes.length - 1], p = point(event)
  if (p && stroke.length < 2000 && strokes.reduce((n, s) => n + s.length, 0) < 10000) { stroke.push(p); redraw() }
}
function end() {
  if (!writing) return
  writing = false; strokes = strokes.filter(s => s.length >= 2); redraw()
  emit('update:modelValue', strokes.length ? { version: 1, width: 600, height: 240, strokes: strokes.map(s => s.map(p => [...p])) } : null)
}
function clear() { if (props.disabled) return; writing = false; strokes = []; redraw(); emit('update:modelValue', null) }
watch(() => props.modelValue, value => { if (!writing) { strokes = value?.strokes?.map(s => s.map(p => [...p])) || []; redraw() } })
onMounted(async () => {
  await nextTick()
  // [WEB: https://uniapp.dcloud.net.cn/api/canvas/createCanvasContext.html] 自定义组件传入实例。
  if (typeof uni.createCanvasContext === 'function') context = uni.createCanvasContext(canvasId, instance.proxy)
  strokes = props.modelValue?.strokes?.map(s => s.map(p => [...p])) || []; redraw()
  // [WEB: https://uniapp.dcloud.io/api/ui/nodes-info] PM于2026-12-03核实组件作用域测量。
  if (typeof uni.createSelectorQuery === 'function') {
    uni.createSelectorQuery().in(instance.proxy).select(`#${canvasId}`).boundingClientRect(async rect => {
      if (!rect || !(rect.width > 0)) return
      bounds.value = { left: rect.left, top: rect.top, width: rect.width, height: rect.width * 240 / 600 }
      await nextTick(); redraw()
    }).exec()
  }
})
</script>
<style scoped>
.signature-canvas { width: 100%; background: white; border: 1px solid var(--line); border-radius: 12rpx; }
.signature-pad .row { margin-top: 16rpx; align-items: center; justify-content: space-between; }
</style>
