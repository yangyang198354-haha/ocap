<template>
  <div class="neon-login-art" :data-motion="visible ? 'on' : 'off'">
    <div class="neon-login-scene">
      <img class="neon-landscape" :src="landscape" alt="" width="2352" height="1008" fetchpriority="high" decoding="async" />
      <img v-if="ambient" class="neon-nebula" :src="glow" alt="" width="3216" height="1376" fetchpriority="low" decoding="async" />
      <div class="neon-stars"><span v-for="star in stars" :key="star.id" class="neon-star" :style="star.style" /></div>
    </div>
    <div class="neon-login-hero">
      <p class="neon-login-eyebrow">A CONNECTED COMMUNITY</p>
      <div class="neon-login-brand">
        <div class="neon-leaf"><BrandMark /></div>
        <BrandWordmark class="neon-wordmark" theme="neon" sweep="neon" />
      </div>
      <div class="neon-hero-rule" />
      <p class="neon-hero-note">让科技连接邻里，让参与共建美好。</p>
      <p class="neon-hero-features">信息公开<span>·</span>议事协同<span>·</span>社区共建</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
import landscape from './neon-layers/landscape.png'
import BrandMark from '../BrandMark.vue'
import BrandWordmark from '../BrandWordmark.vue'
import glow from './neon-layers/glow.png'

const visible = ref(true), ambient = ref(false)
const stars = Array.from({ length: 36 }, (_, n) => ({ id: n, style: {
  '--star-x': `${(n * 37.31) % 100}%`, '--star-y': `${(n * 19.73) % 81}%`,
  '--star-size': `${n % 7 === 0 ? 2 : 1}px`, '--star-time': `${4 + n % 6}s`, '--star-delay': `-${n % 9}s`
} }))
let timer, media
function syncMotion() {
  clearTimeout(timer)
  visible.value = !document.hidden && !media?.matches && document.documentElement.dataset.perf !== 'low'
  // 光雾是可选装饰，先显示登录表单和品牌，再加载额外图层。
  if (visible.value && !ambient.value) timer = setTimeout(() => { ambient.value = true }, 1600)
}
onMounted(() => {
  media = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  syncMotion()
  document.addEventListener('visibilitychange', syncMotion)
  media?.addEventListener?.('change', syncMotion)
})
onBeforeUnmount(() => {
  clearTimeout(timer)
  document.removeEventListener('visibilitychange', syncMotion)
  media?.removeEventListener?.('change', syncMotion)
})
</script>
