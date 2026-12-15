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
        <div class="terminal-leaf"><BrandMark /></div>
        <BrandWordmark class="terminal-wordmark" theme="terminal" sweep="terminal" />
      </div>
      <div class="terminal-hero-rule" />
      <div class="terminal-login-console">
        <div class="terminal-console-head"><span>COMMUNITY CONSOLE</span><span>CYBER MAPLE</span></div>
        <div class="terminal-console-body"><p><span>&gt;</span> boot cyber-maple <em>done</em></p><p><span>&gt;</span> init community-console <em>ready</em></p><p><span>&gt;</span> awaiting identification<span class="terminal-cursor">▌</span></p></div>
      </div>
      <p class="terminal-hero-note">让科技连接邻里，让参与共建美好。</p>
      <p class="terminal-hero-features">信息公开<span>·</span>议事协同<span>·</span>社区共建</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
import landscape from './terminal-layers/landscape.png'
import BrandMark from '../BrandMark.vue'
import BrandWordmark from '../BrandWordmark.vue'
import glow from './terminal-layers/circuits.png'

const visible = ref(true), ambient = ref(false)
const columns = Array.from({ length: 24 }, (_, n) => ({ id: n,
  text: Array.from({ length: 26 }, (_, i) => (i * 7 + n * 3) % 11 < 5 ? '0' : '1').join('\n'),
  style: { '--matrix-x': `${(n * 43.7) % 100}%`, '--matrix-time': `${22 + n % 12}s`,
    '--matrix-delay': `-${n * 1.37}s`, '--matrix-opacity': .38 + (n % 5) * .035 }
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
