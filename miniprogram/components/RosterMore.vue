<template>
  <view v-if="roster.loading" class="wb-note">正在加载名单…</view>
  <button v-else-if="roster.failed" class="wb-button small" @click="emit('more')">加载失败，点击重试</button>
  <button v-else-if="roster.more" class="roster-more wb-button small" @click="emit('more')">加载更多</button>
</template>

<script setup>
import { getCurrentInstance, onMounted, onUnmounted, watch } from 'vue'

const props = defineProps({ roster: Object })
const emit = defineEmits(['more'])
const instance = getCurrentInstance()
let observer
function disconnect() {
  observer?.disconnect()
  observer = null
}
function observe() {
  disconnect()
  const { more, loading, failed } = props.roster
  if (!more || loading || failed || !uni.createIntersectionObserver) return
  try {
    const current = uni.createIntersectionObserver(instance.proxy)
    observer = current
    current.relativeToViewport({ bottom: 80 }).observe('.roster-more', entry => {
      if (observer !== current || entry.intersectionRatio <= 0) return
      disconnect()
      emit('more')
    })
  } catch {
    // 低版本客户端仍可点击加载。
    disconnect()
  }
}
onMounted(observe)
watch(() => [props.roster.loading, props.roster.rows.length, props.roster.selected], observe, { flush: 'post' })
onUnmounted(disconnect)
</script>
