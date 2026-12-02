<template>
  <div class="terminal-login-art" :data-motion="visible ? 'on' : 'off'">
    <div class="terminal-login-scene">
      <img class="terminal-landscape" :src="landscape" alt="" width="3136" height="1344" fetchpriority="high" decoding="async" />
      <img v-if="ambient" class="terminal-nebula" :src="glow" alt="" width="3136" height="1344" fetchpriority="low" decoding="async" />
      <div class="terminal-matrix"><span v-for="column in columns" :key="column.id" class="terminal-matrix-column" :style="column.style">{{ column.text }}</span></div>
      <div v-if="ambient" class="terminal-circuit-flow" :style="{ maskImage: `url(${glow})`, WebkitMaskImage: `url(${glow})` }" />
      <div class="terminal-scanlines" />
    </div>
    <div class="terminal-login-hero">
      <p class="terminal-login-eyebrow">COMMUNITY ACCESS TERMINAL</p>
      <div class="terminal-login-brand">
        <div class="terminal-leaf"><img class="brand-mark" :src="maple" alt="" width="3136" height="1344" decoding="async" /></div>
        <svg class="terminal-wordmark" viewBox="1190 350 1740 630" focusable="false" role="presentation">
          <defs>
            <mask :id="maskId" maskUnits="userSpaceOnUse" x="1190" y="350" width="1740" height="630"><image :href="wordmark" width="3136" height="1344" /></mask>
            <linearGradient :id="sweepId"><stop class="terminal-sweep-edge" offset="0" /><stop class="terminal-sweep-soft" offset=".4" /><stop class="terminal-sweep-core" offset=".5" /><stop class="terminal-sweep-soft" offset=".6" /><stop class="terminal-sweep-edge" offset="1" /></linearGradient>
            <radialGradient :id="pulseId"><stop class="terminal-pulse-core" /><stop class="terminal-pulse-edge" offset="1" /></radialGradient>
          </defs>
          <image :href="wordmark" width="3136" height="1344" />
          <g :mask="`url(#${maskId})`"><rect class="terminal-at-pulse" x="1790" y="410" width="270" height="280" :fill="`url(#${pulseId})`" /><rect class="terminal-letter-sweep" x="900" y="350" width="290" height="630" :fill="`url(#${sweepId})`" /></g>
        </svg>
      </div>
      <div class="terminal-hero-rule" />
      <div class="terminal-login-console">
        <div class="terminal-console-head"><span>COMMUNITY CONSOLE</span><span>CYBER@HFL</span></div>
        <div class="terminal-console-body"><p><span>&gt;</span> boot cyber@hongfengling <em>done</em></p><p><span>&gt;</span> init community-console <em>ready</em></p><p><span>&gt;</span> awaiting identification<span class="terminal-cursor">▌</span></p></div>
      </div>
      <p class="terminal-hero-note">让科技连接邻里，让参与共建美好。</p>
      <p class="terminal-hero-features">信息公开<span>·</span>议事协同<span>·</span>社区共建</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref, useId } from 'vue'
import landscape from './terminal-layers/landscape.png'
import maple from './terminal-layers/maple.png'
import wordmark from './terminal-layers/wordmark.png'
import glow from './terminal-layers/circuits.png'

const id = useId()
const maskId = `terminal-ink-${id}`, sweepId = `terminal-sweep-${id}`, pulseId = `terminal-pulse-${id}`
const visible = ref(true), ambient = ref(false)
const columns = Array.from({ length: 24 }, (_, n) => ({ id: n,
  text: Array.from({ length: 26 }, (_, i) => (i * 7 + n * 3) % 11 < 5 ? '0' : '1').join('\n'),
  style: { '--matrix-x': `${(n * 43.7) % 100}%`, '--matrix-time': `${17 + n % 12}s`,
    '--matrix-delay': `-${n * 1.37}s`, '--matrix-opacity': .08 + (n % 5) * .025 }
}))
let timer, media
function syncMotion() {
  clearTimeout(timer)
  visible.value = !document.hidden && !media?.matches && document.documentElement.dataset.perf !== 'low'
  // 电路高光延后加载，让表单和品牌先显示；静态模式不请求额外装饰。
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
