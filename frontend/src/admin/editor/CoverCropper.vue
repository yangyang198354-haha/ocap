<template>
  <el-dialog v-model="visible" class="cover-crop-dialog" title="裁剪列表封面 · 2.35:1" width="min(800px, 94vw)" top="4vh" append-to-body
             destroy-on-close @closed="stopDrag">
    <p class="muted">拖动选框选择区域，拖动四角调整大小。封面仅用于信息公开列表，原图会保留。</p>
    <el-alert v-if="error" :title="error" type="error" :closable="false" />
    <div ref="stage" class="crop-stage" :style="stageStyle" @pointerdown="startDrag($event, 'move', true)">
      <img v-if="visible" :key="source.mediaId" :src="source.url" alt="待裁剪的原图" draggable="false" @load="imageLoaded" @error="imageFailed" />
      <div v-if="ready" class="crop-selection" :style="selectionStyle" role="group" aria-label="封面选区"
           tabindex="0" @pointerdown.stop="startDrag($event, 'move')" @keydown="moveWithKeyboard">
        <svg class="crop-grid" viewBox="0 0 300 300" preserveAspectRatio="none" aria-hidden="true">
          <path d="M100 0V300M200 0V300M0 100H300M0 200H300" fill="none" stroke="currentColor" />
        </svg>
        <span v-for="corner in ['nw', 'ne', 'sw', 'se']" :key="corner" class="crop-handle" :class="`crop-handle-${corner}`"
              aria-hidden="true" @pointerdown.stop="startDrag($event, corner)" />
      </div>
    </div>
    <template v-if="ready">
      <div class="crop-controls row">
        <el-button @click="scale(.85)">缩小选区</el-button>
        <el-button @click="scale(1.15)">放大选区</el-button>
        <el-button @click="reset">重置选区</el-button>
      </div>
      <p class="muted">选框获得焦点后，可用方向键移动；按住 Shift 加速。选区约 {{ cropPixels }} 像素。</p>
      <div class="crop-preview">
        <span class="control-label">列表封面预览</span>
        <CoverImage :src="source.url" :crop="crop" alt="裁剪后的封面预览" />
      </div>
    </template>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :disabled="!ready" @click="confirm">使用此选区</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import CoverImage from '@/shared/CoverImage.vue'
import { COVER_ASPECT, fitCrop, isValidCrop, moveCrop, resizeCrop, scaleCrop } from '@/shared/coverCrop'

const emit = defineEmits(['selected'])
const visible = ref(false)
const source = ref({})
const crop = ref(null)
const stage = ref(null)
const imageWidth = ref(0)
const imageHeight = ref(0)
const error = ref('')
let previousCrop = null
let drag = null
const ready = computed(() => imageWidth.value > 0 && imageHeight.value > 0 && isValidCrop(crop.value) && !error.value)
const stageStyle = computed(() => ({ width: `${imageWidth.value ? Math.min(720, 420 * imageWidth.value / imageHeight.value) : 720}px`,
  aspectRatio: imageWidth.value ? `${imageWidth.value} / ${imageHeight.value}` : '2.35 / 1' }))
const selectionStyle = computed(() => crop.value ? ({ left: `${crop.value.x * 100}%`, top: `${crop.value.y * 100}%`,
  width: `${crop.value.width * 100}%`, height: `${crop.value.height * 100}%` }) : {})
const cropPixels = computed(() => ready.value ? `${Math.round(crop.value.width * imageWidth.value)} × ${Math.round(crop.value.height * imageHeight.value)}` : '')

function open(item, savedCrop = null) {
  stopDrag()
  source.value = item
  previousCrop = savedCrop ? { ...savedCrop } : null
  crop.value = null
  imageWidth.value = 0
  imageHeight.value = 0
  error.value = ''
  visible.value = true
}
function imageLoaded(event) {
  imageWidth.value = event.target.naturalWidth
  imageHeight.value = event.target.naturalHeight
  if (!imageWidth.value || !imageHeight.value) { imageFailed(); return }
  const aspect = previousCrop?.width * imageWidth.value / (previousCrop?.height * imageHeight.value)
  crop.value = isValidCrop(previousCrop) && Math.abs(aspect - COVER_ASPECT) < .001 ? { ...previousCrop } : fitCrop(imageWidth.value, imageHeight.value)
}
function imageFailed() { error.value = '图片加载失败，请重新选择或刷新素材链接后重试' }
function reset() { crop.value = fitCrop(imageWidth.value, imageHeight.value) }
function scale(factor) { crop.value = scaleCrop(crop.value, factor, imageWidth.value, imageHeight.value) }
function startDrag(event, corner, recenter = false) {
  if (!ready.value || event.button !== 0) return
  event.preventDefault()
  stopDrag()
  const rect = stage.value.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  if (recenter) crop.value = moveCrop(crop.value, (event.clientX - rect.left) / rect.width - crop.value.x - crop.value.width / 2,
    (event.clientY - rect.top) / rect.height - crop.value.y - crop.value.height / 2)
  drag = { crop: { ...crop.value }, corner, pointerId: event.pointerId, x: event.clientX, y: event.clientY, rect }
  window.addEventListener('pointermove', dragMove)
  window.addEventListener('pointerup', stopDrag)
  window.addEventListener('pointercancel', stopDrag)
  window.addEventListener('blur', stopDrag)
}
function dragMove(event) {
  if (!drag || drag.pointerId !== event.pointerId) return
  const dx = (event.clientX - drag.x) / drag.rect.width
  const dy = (event.clientY - drag.y) / drag.rect.height
  crop.value = drag.corner === 'move' ? moveCrop(drag.crop, dx, dy)
    : resizeCrop(drag.crop, drag.corner, dx, dy, imageWidth.value, imageHeight.value)
}
function stopDrag() {
  drag = null
  window.removeEventListener('pointermove', dragMove)
  window.removeEventListener('pointerup', stopDrag)
  window.removeEventListener('pointercancel', stopDrag)
  window.removeEventListener('blur', stopDrag)
}
function moveWithKeyboard(event) {
  if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) return
  event.preventDefault()
  const step = event.shiftKey ? .05 : .01
  crop.value = moveCrop(crop.value, event.key === 'ArrowLeft' ? -step : event.key === 'ArrowRight' ? step : 0,
    event.key === 'ArrowUp' ? -step : event.key === 'ArrowDown' ? step : 0)
}
function confirm() {
  if (!ready.value) return
  emit('selected', { ...source.value, crop: { ...crop.value } })
  visible.value = false
}
watch(visible, value => { if (!value) stopDrag() })
onBeforeUnmount(stopDrag)
defineExpose({ open })
</script>

<style scoped>
.crop-stage { position: relative; max-width: 100%; margin: 16px auto; overflow: hidden; touch-action: none; user-select: none; background: var(--glass); }
.crop-stage > img { display: block; width: 100%; height: 100%; object-fit: contain; pointer-events: none; }
.crop-selection { position: absolute; box-sizing: border-box; cursor: move; outline: 2px solid var(--accent-text); box-shadow: var(--cover-crop-shade); }
.crop-grid { display: block; width: 100%; height: 100%; color: var(--accent-text); pointer-events: none; }
.crop-handle { position: absolute; width: 16px; height: 16px; background: var(--accent-text); border: var(--border-control); }
.crop-handle-nw { top: 0; left: 0; cursor: nwse-resize; }
.crop-handle-ne { top: 0; right: 0; cursor: nesw-resize; }
.crop-handle-sw { bottom: 0; left: 0; cursor: nesw-resize; }
.crop-handle-se { bottom: 0; right: 0; cursor: nwse-resize; }
.crop-controls { margin-top: 16px; }
.crop-preview { display: grid; gap: 8px; width: 240px; max-width: 100%; }
</style>

<style>
.cover-crop-dialog.el-dialog { display: flex; flex-direction: column; max-height: 92dvh; margin-bottom: 4vh; }
.cover-crop-dialog .el-dialog__header, .cover-crop-dialog .el-dialog__footer { flex: none; }
.cover-crop-dialog .el-dialog__body { min-height: 0; overflow-y: auto; }
</style>
