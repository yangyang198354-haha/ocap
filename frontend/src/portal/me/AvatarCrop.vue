<template>
  <el-dialog :model-value="true" title="裁剪头像" width="min(440px,94vw)" append-to-body @close="$emit('cancel')">
    <div class="avatar-crop" @pointerdown="start" @pointermove="drag">
      <img ref="image" :src="url" alt="裁剪预览" draggable="false" :style="imageStyle" @load="ready=true" @error="failed=true" />
    </div>
    <p v-if="failed" role="alert">无法读取这张图片，请选择其他 JPG 或 PNG 图片。</p>
    <p v-else class="muted">拖动图片调整位置，滑动缩放。{{ staged?'保存资料后更新头像。':'确认后将立即更新头像。' }}</p>
    <el-slider v-model="zoom" :min="1" :max="3" :step="0.05" aria-label="头像缩放" @input="clampOffset" />
    <template #footer>
      <el-button @click="$emit('cancel')">取消</el-button>
      <el-button type="primary" :disabled="!ready || saving" @click="apply">{{ staged?'使用头像':'确认上传' }}</el-button>
    </template>
  </el-dialog>
</template>
<script setup>
import { computed, onUnmounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
const props = defineProps({ staged:Boolean, file: { type:File, required:true } })
const emit = defineEmits(['accept','cancel'])
const url = URL.createObjectURL(props.file)
const image = ref(null)
const ready = ref(false)
const failed = ref(false)
const saving = ref(false)
const zoom = ref(1)
const offset = reactive({x:0,y:0})
const edge = 224
const scale = computed(() => ready.value ? edge*zoom.value/Math.min(image.value.naturalWidth,image.value.naturalHeight) : 1)
const imageStyle = computed(() => ready.value ? {
  width: image.value.naturalWidth*scale.value+'px',
  height: image.value.naturalHeight*scale.value+'px',
  transform: 'translate('+offset.x+'px,'+offset.y+'px)'
} : {})
function clampOffset() {
  if (!ready.value) return
  for (const [axis,dimension] of [['x','naturalWidth'], ['y','naturalHeight']]) {
    const max = Math.max(0,(image.value[dimension]*scale.value-edge)/2)
    offset[axis] = Math.max(-max,Math.min(max,offset[axis]))
  }
}
let origin
function start(event) {
  event.currentTarget.setPointerCapture(event.pointerId)
  origin = {x:event.clientX-offset.x, y:event.clientY-offset.y}
}
function drag(event) {
  if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
  offset.x = event.clientX-origin.x
  offset.y = event.clientY-origin.y
  clampOffset()
}
function apply() {
  if (!ready.value || saving.value) return
  const img = image.value
  const size = edge/scale.value
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = Math.min(512,Math.max(1,Math.round(size)))
  canvas.getContext('2d').drawImage(img,(img.naturalWidth-size)/2-offset.x/scale.value,
    (img.naturalHeight-size)/2-offset.y/scale.value,size,size,0,0,canvas.width,canvas.height)
  saving.value = true
  canvas.toBlob(blob => {
    saving.value = false
    if (!blob) return ElMessage.error('头像处理失败')
    emit('accept',new File([blob],'avatar.png',{type:'image/png'}))
  },'image/png')
}
onUnmounted(() => URL.revokeObjectURL(url))
</script>
<style scoped>
.avatar-crop { width:224px; height:224px; margin:auto; display:flex; justify-content:center; align-items:center; overflow:hidden; background:var(--glass); border-radius:50%; touch-action:none; cursor:move }
.avatar-crop img { flex:none; max-width:none; pointer-events:none }
</style>
