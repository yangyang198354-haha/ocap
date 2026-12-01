<template>
  <div class="aurora-login-art" :data-motion="visible ? 'on' : 'off'">
    <div class="aurora-login-scene">
      <img class="aurora-landscape" :src="landscape" alt="" width="3024" height="1296" fetchpriority="high" decoding="async" />
      <img v-if="ambient" class="aurora-nebula" :src="glow" alt="" width="3024" height="1296" fetchpriority="low" decoding="async" />
      <div class="aurora-stars"><span v-for="star in stars" :key="star.id" class="aurora-star" :style="star.style" /></div>
    </div>
    <div class="aurora-login-hero">
      <p class="aurora-login-eyebrow">A CONNECTED COMMUNITY</p>
      <div class="aurora-login-brand">
        <div class="aurora-leaf"><img class="brand-mark" :src="maple" alt="" width="3024" height="1296" decoding="async" /></div>
        <svg class="aurora-wordmark" viewBox="1200 440 1130 420" focusable="false" role="presentation">
          <defs>
            <mask :id="maskId" maskUnits="userSpaceOnUse" x="1200" y="440" width="1130" height="420"><image :href="wordmark" width="3024" height="1296" /></mask>
            <linearGradient :id="sweepId"><stop class="aurora-sweep-edge" offset="0" /><stop class="aurora-sweep-soft" offset=".4" /><stop class="aurora-sweep-core" offset=".5" /><stop class="aurora-sweep-soft" offset=".6" /><stop class="aurora-sweep-edge" offset="1" /></linearGradient>
            <radialGradient :id="pulseId"><stop class="aurora-pulse-core" /><stop class="aurora-pulse-edge" offset="1" /></radialGradient>
          </defs>
          <image :href="wordmark" width="3024" height="1296" />
          <g :mask="`url(#${maskId})`"><rect class="aurora-at-pulse" x="1570" y="460" width="200" height="200" :fill="`url(#${pulseId})`" /><rect class="aurora-letter-sweep" x="850" y="400" width="230" height="460" :fill="`url(#${sweepId})`" /></g>
        </svg>
      </div>
      <div class="aurora-hero-rule" />
      <p class="aurora-hero-note">让科技连接邻里，让参与共建美好。</p>
      <p class="aurora-hero-features">信息公开<span>·</span>议事协同<span>·</span>社区共建</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref, useId } from 'vue'
import landscape from './aurora-layers/landscape.png'
import maple from './aurora-layers/maple.png'
import wordmark from './aurora-layers/wordmark.png'
import glow from './aurora-layers/glow.png'

const id = useId()
const maskId = `aurora-ink-${id}`, sweepId = `aurora-sweep-${id}`, pulseId = `aurora-pulse-${id}`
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
