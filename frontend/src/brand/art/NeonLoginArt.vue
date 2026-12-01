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
        <div class="neon-leaf"><img class="brand-mark" :src="maple" alt="" width="3216" height="1376" decoding="async" /></div>
        <svg class="neon-wordmark" viewBox="1270 470 1220 440" focusable="false" role="presentation">
          <defs>
            <mask :id="maskId" maskUnits="userSpaceOnUse" x="1270" y="470" width="1220" height="440"><image :href="wordmark" width="3216" height="1376" /></mask>
            <linearGradient :id="sweepId"><stop class="neon-sweep-edge" offset="0" /><stop class="neon-sweep-soft" offset=".4" /><stop class="neon-sweep-core" offset=".5" /><stop class="neon-sweep-soft" offset=".6" /><stop class="neon-sweep-edge" offset="1" /></linearGradient>
            <radialGradient :id="pulseId"><stop class="neon-pulse-core" /><stop class="neon-pulse-edge" offset="1" /></radialGradient>
          </defs>
          <image :href="wordmark" width="3216" height="1376" />
          <g :mask="`url(#${maskId})`"><rect class="neon-at-pulse" x="1660" y="485" width="220" height="220" :fill="`url(#${pulseId})`" /><rect class="neon-letter-sweep" x="900" y="430" width="260" height="490" :fill="`url(#${sweepId})`" /></g>
        </svg>
      </div>
      <div class="neon-hero-rule" />
      <p class="neon-hero-note">让科技连接邻里，让参与共建美好。</p>
      <p class="neon-hero-features">信息公开<span>·</span>议事协同<span>·</span>社区共建</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref, useId } from 'vue'
import landscape from './neon-layers/landscape.png'
import maple from './neon-layers/maple.png'
import wordmark from './neon-layers/wordmark.png'
import glow from './neon-layers/glow.png'

const id = useId()
const maskId = `neon-ink-${id}`, sweepId = `neon-sweep-${id}`, pulseId = `neon-pulse-${id}`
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
