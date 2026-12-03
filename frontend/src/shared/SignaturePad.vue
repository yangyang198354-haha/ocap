<!-- MOD-SIG-05：规范化600×240笔画，鼠标/触控/笔均使用Pointer Events。 -->
<template>
  <div class="signature-pad">
    <canvas ref="canvas" width="600" height="240" aria-label="手写姓名签字区域"
            @pointerdown="start" @pointermove="move" @pointerup="end" @pointercancel="end" />
    <div class="row"><span class="muted">请在框内手写本人姓名</span><el-button size="small" :disabled="disabled" @click="clear">清空重写</el-button></div>
  </div>
</template>
<script setup>
import { onMounted, ref, watch } from 'vue'
const props = defineProps({ modelValue: { type: Object, default: null }, disabled: Boolean })
const emit = defineEmits(['update:modelValue'])
const canvas = ref(null)
let strokes = [], active = null
function redraw() {
  let context
  try { context = canvas.value?.getContext('2d') } catch { return }
  if (!context) return
  context.clearRect(0, 0, 600, 240)
  context.fillStyle = 'white'; context.fillRect(0, 0, 600, 240)
  context.strokeStyle = 'black'; context.lineWidth = 2; context.lineCap = 'round'; context.lineJoin = 'round'
  for (const stroke of strokes) {
    if (!stroke.length) continue
    context.beginPath(); context.moveTo(...stroke[0]); stroke.slice(1).forEach(p => context.lineTo(...p)); context.stroke()
  }
}
function point(event) {
  const box = canvas.value.getBoundingClientRect()
  return [Math.max(0, Math.min(600, (event.clientX - box.left) * 600 / (box.width || 600))),
    Math.max(0, Math.min(240, (event.clientY - box.top) * 240 / (box.height || 240)))]
}
function publish() {
  const complete = strokes.filter(s => s.length >= 2)
  emit('update:modelValue', complete.length ? { version: 1, width: 600, height: 240, strokes: complete.map(s => s.map(p => [...p])) } : null)
}
function start(event) {
  if (props.disabled || active !== null || strokes.length >= 100 || (event.button !== undefined && event.button !== 0)) return
  active = event.pointerId
  canvas.value.setPointerCapture?.(event.pointerId)
  strokes.push([point(event)])
  event.preventDefault()
}
function move(event) {
  if (active !== event.pointerId || props.disabled) return
  const stroke = strokes.at(-1)
  if (stroke.length >= 2000 || strokes.reduce((n, s) => n + s.length, 0) >= 10000) return
  stroke.push(point(event)); redraw()
  event.preventDefault()
}
function end(event) {
  if (active !== event.pointerId) return
  active = null
  strokes = strokes.filter(s => s.length >= 2)
  redraw(); publish()
}
function clear() { if (props.disabled) return; active = null; strokes = []; redraw(); publish() }
watch(() => props.modelValue, value => {
  if (active !== null) return
  strokes = value?.strokes?.map(s => s.map(p => [...p])) || []; redraw()
})
onMounted(() => { strokes = props.modelValue?.strokes || []; redraw() })
</script>
<style scoped>
canvas { display: block; width: 100%; aspect-ratio: 5 / 2; background: white; border: 1px solid var(--line); border-radius: 8px; touch-action: none; cursor: crosshair; }
.signature-pad .row { justify-content: space-between; margin-top: 8px; }
</style>
