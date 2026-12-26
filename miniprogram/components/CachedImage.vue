<template>
  <image class="cached-image" :src="source" :mode="mode" :lazy-load="!priority"
         @error="failed" @tap="preview" />
</template>

<script setup>
import { getCurrentInstance, onMounted, onUnmounted, ref, watch } from 'vue'
import { cachedImage } from '@/utils/imageCache'
import { getToken } from '@/utils/http'

const props = defineProps({
  src: String, version: String, priority: Boolean,
  mode: { type: String, default: 'aspectFill' }, zoom: Boolean
})
const emit = defineEmits(['error'])
const instance = getCurrentInstance()
const source = ref('')
let visible = false, observer, sequence = 0
async function load() {
  const n = ++sequence
  if (!visible || !props.src) return
  const token = getToken()
  const url = props.src
  const variant = url.split('?')[0].endsWith('/cover') ? 'thumb:' : 'full:'
  const file = await cachedImage(url, variant + props.version).catch(() => url)
  if (n !== sequence || token !== getToken()) return
  source.value = file
  if (!file) emit('error')
}
function failed() {
  if (source.value && source.value !== props.src) source.value = props.src
  else if (source.value) emit('error')
}
function preview() {
  if (props.zoom && source.value) uni.previewImage({ urls: [source.value] })
}
function reveal() {
  if (visible) return
  visible = true
  observer?.disconnect()
  load()
}
onMounted(() => {
  if (props.priority || !uni.createIntersectionObserver) return reveal()
  try {
    observer = uni.createIntersectionObserver(instance.proxy)
    observer.relativeToViewport({ bottom: 360, top: 100 }).observe('.cached-image', e => {
      if (e.intersectionRatio > 0) reveal()
    })
  } catch { reveal() }
})
watch(() => [props.src, props.version], () => { source.value = ''; load() })
onUnmounted(() => { sequence++; observer?.disconnect() })
</script>

<style scoped>
.cached-image { display:block; width:100%; height:100%; min-height:38px; border-radius:inherit; background:var(--surface-tint) }
</style>
