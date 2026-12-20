<template>
  <section class="city-banner" aria-label="欢迎">
    <div class="city-scene" :class="theme.current" aria-hidden="true">
      <img class="landscape" :src="scene.landscape" alt="" decoding="async" />
      <img class="light" :src="scene.light" alt="" decoding="async" fetchpriority="low" />
      <div class="particles">
        <i v-for="i in 42" :key="i" :data-bits="theme.current === 'terminal' ? (i * 7583).toString(2).slice(-9) : null" :style="{
          left: (i * 73 % 101) + '%', top: (i * i * 31 % 97 - 4) + '%', animationDelay: (-i * 3.71) + 's'
        }" />
      </div>
    </div>
    <div v-if="!admin" class="welcome-maple" :class="{ 'maple-terminal': theme.current === 'terminal' }" aria-hidden="true">
      <div class="maple-blade">
        <img class="maple-image" :src="leaves[theme.current]" alt="" />
        <i v-for="branch in branches" :key="branch" class="maple-pulse" :class="'vein-' + branch" />
      </div>
    </div>
    <HomeWeather v-slot="{ hour }" :calendar-only="admin">
      <h2 v-if="name">{{ greeting(hour) }}，<span :title="name">{{ name }}</span></h2>
      <span v-else class="hero-sk-title" />
      <div class="city-identity"><slot /></div>
    </HomeWeather>
  </section>
</template>
<script setup>
import { computed } from 'vue'
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
import HomeWeather from '@/portal/HomeWeather.vue'
import neon from '@/brand/art/neon-layers/landscape.png'
import neonLight from '@/brand/art/neon-layers/glow.png'
import terminal from '@/brand/art/terminal-layers/landscape.png'
import circuits from '@/brand/art/terminal-layers/circuits.png'
import aurora from '@/brand/art/aurora-layers/landscape.png'
import auroraLight from '@/brand/art/aurora-layers/glow.png'

import bentoLeaf from '../../../miniprogram/static/login/bento-maple.png'
import neonLeaf from '../../../miniprogram/static/login/neon-maple.png'
import terminalLeaf from '../../../miniprogram/static/login/terminal-maple.png'

const leaves = { bento: bentoLeaf, neon: neonLeaf, terminal: terminalLeaf }
const branches = ['stem', 'center', 'east', 'west', 'fork', 'tip', 'lower-east', 'lower-west']
const props = defineProps({ name: String, admin: Boolean })
const theme = props.admin ? useAdminThemeStore() : useThemeStore()
// 仅复用登录页的背景与光效，切换主题时浏览器只请求当前场景。
const scenes = {
  neon: { landscape: neon, light: neonLight },
  terminal: { landscape: terminal, light: circuits },
  bento: { landscape: aurora, light: auroraLight }
}
const scene = computed(() => scenes[theme.current] || scenes.neon)
function greeting(hour) {
  if (hour < 5 || hour >= 18) return '晚上好'
  if (hour < 11) return '早上好'
  return hour < 14 ? '中午好' : '下午好'
}
</script>
<style scoped src="../../../miniprogram/theme/welcome-maple.css"></style>
<style scoped>
.welcome-maple { position:absolute; width:clamp(72px,13cqi,146px); right:10%; top:50%; transform:translateY(-50%); pointer-events:none }
.city-banner:has(.welcome-maple) { min-height:clamp(176px,13vw,214px) }
@media(max-width:600px){.welcome-maple{right:4%;top:60%}}

.city-banner {
  position:relative; isolation:isolate; display:grid; align-items:center; box-sizing:border-box;
  overflow:hidden; min-height:clamp(210px,16.35vw,264px); border-radius:var(--panel-radius);
  background:var(--sky); border:1px solid var(--panel-edge); box-shadow:var(--panel-shadow);
  grid-column:1/-1; padding:24px 3.8%; container-type:inline-size;
}
.city-scene,.city-scene img,.city-scene::after,.particles {
  position:absolute; inset:0; width:100%; height:100%; pointer-events:none;
}
.city-scene { z-index:-1; overflow:hidden }
.city-scene::after {
  content:""; background:linear-gradient(90deg,var(--sky),color-mix(in srgb,var(--sky) 84%,transparent) 25%,transparent 60%);
}
.city-scene img { object-fit:cover; object-position:50% 85% }
.light { mix-blend-mode:screen; opacity:.34; animation:drift 18s ease-in-out infinite alternate }
.bento .light { object-position:50% 59%; opacity:.8; mix-blend-mode:overlay }
.terminal { background:radial-gradient(circle at 75% 50%,var(--sky-glow),var(--sky) 36%) }
.terminal img { object-fit:fill; transform:scaleX(-1); mix-blend-mode:screen }
.terminal .light { opacity:.9; animation:pulse 5s ease-in-out infinite alternate }
.terminal::before {
  content:""; position:absolute; inset:0; z-index:1; background:repeating-linear-gradient(var(--sky-scanline) 0 1px,transparent 1px 4px);
}
.particles { left:35%; width:65%; overflow:hidden }
.particles i {
  position:absolute; width:2px; height:2px; border-radius:50%; background:var(--sky-star);
  box-shadow:0 0 6px 1px var(--sky-glow); animation:blink 4s infinite ease-in-out alternate;
}
.terminal .particles i {
  background:none; color:var(--sky-star); box-shadow:none; writing-mode:vertical-rl; text-orientation:upright;
  font:10px/1 monospace; opacity:.14; animation:fall 14s linear infinite;
}
.terminal .particles i::before { content:attr(data-bits) }
@keyframes drift { to { transform:scale(1.09) translateX(2%) } }
@keyframes pulse { to { opacity:.35 } }
@keyframes blink { from { opacity:.08 } to { opacity:.88; transform:translateY(-6px) } }
@keyframes fall { 0% { opacity:0; transform:translateY(-110px) } 45% { opacity:.2 } 100% { opacity:0; transform:translateY(100px) } }
@media (prefers-reduced-motion:reduce) {
  .city-scene .light,.city-scene .particles i { animation:none }
}
.city-banner h2 {
  display:flex; align-items:center; font-size:clamp(28px,3.8cqi,48px); line-height:1.4;
  color:var(--text); margin:9px 0 11px; max-width:56%; white-space:nowrap; font-weight:750;
}
h2 span { color:var(--accent); overflow:hidden; text-overflow:ellipsis }
:global(html[data-theme=neon] .city-banner h2 span) { background:var(--name-ink); background-clip:text; color:transparent }
:global(html[data-theme=terminal] .city-banner h2::after) { content:""; flex:none; width:.4em; height:.86em; background:var(--accent); margin-left:.2em }
.hero-sk-title { width:42%; height:34px; margin-block:12px; background:var(--glass); border-radius:var(--radius-md) }
.city-identity { display:flex; align-items:center; gap:10px; font-size:13px; color:var(--text); order:2; margin-top:9px; flex-wrap:wrap }
.city-banner :deep(.home-weather) { color:var(--text); align-self:center; margin:0; min-width:0; --weather-icon:var(--sky-sun) }
.city-banner :deep(.home-weather-capsule) { display:flex; align-items:flex-start; flex-direction:column; gap:0; background:none; padding:0; border:0; box-shadow:none; backdrop-filter:none }
.city-banner :deep(.home-calendar), .city-banner :deep(.home-calendar-main),
.city-banner :deep(.home-weather-description) { display:flex; align-items:center; gap:9px; font-size:14px; flex-wrap:wrap }
.city-banner :deep(.home-calendar *) { font-size:14px; color:inherit; margin:0; line-height:1.45 }
.city-banner :deep(.home-calendar-weekday) { border:0; padding:0 }
.city-banner :deep(.home-calendar-lunar) { border-left:1px solid var(--muted); padding-left:10px }
.city-banner :deep(.home-weather-summary) { border:0; padding:0; width:auto }
.city-banner :deep(.home-weather-icon) { width:24px; height:24px; font-size:21px; line-height:24px }
.city-banner :deep(.home-weather-temperature) { font-size:19px }
.city-banner :deep(.home-weather-location) { color:inherit; border-left:1px solid var(--muted); padding-left:10px }
.city-banner :deep(.home-weather-panel) { text-align:left; font-size:12px; max-width:56% }
.city-banner :deep(.home-weather-toggle) { margin:0 }
.city-banner :deep(.home-weather-actions) { justify-content:flex-start }
@media(max-width:735px) {
  .city-banner { min-height:178px; padding:16px }
  .city-scene img { object-position:85% 85% }
  .city-scene::after { background:linear-gradient(90deg,var(--sky),color-mix(in srgb,var(--sky) 90%,transparent) 41%,transparent 77%) }
  .city-banner h2 { font-size:clamp(20px,6.6cqi,29px); max-width:70% }
  .city-banner :deep(.home-calendar-lunar) { display:none }
  .city-banner :deep(.home-calendar *),.city-banner :deep(.home-weather-description),.city-identity { font-size:12px }
  .city-banner :deep(.home-weather-reading) { gap:6px }
  .city-banner :deep(.home-weather-temperature) { font-size:16px }
}
</style>
