<template>
  <section class="city-banner" aria-label="欢迎">
    <div class="city-scene" :class="theme.current" aria-hidden="true">
      <img class="landscape" :src="scenes[theme.current]" alt="" decoding="async" />
    </div>
    <CyberMaple v-if="!admin" class="welcome-maple" :theme="theme.current" />
    <HomeWeather v-slot="{ hour }" :calendar-only="admin">
      <h2 v-if="name">{{ greeting(hour) }}，<span :title="name">{{ name }}</span></h2>
      <span v-else class="hero-sk-title" />
      <div class="city-identity"><slot /></div>
    </HomeWeather>
  </section>
</template>
<script setup>
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
import HomeWeather from '@/portal/HomeWeather.vue'
import CyberMaple from '@/brand/CyberMaple.vue'
import neon from '../../../miniprogram/static/login/neon-scene.jpg'
import bento from '../../../miniprogram/static/login/bento-scene.jpg'
import terminal from '../../../miniprogram/static/login/terminal-scene.jpg'

const props = defineProps({ name: String, admin: Boolean })
const theme = props.admin ? useAdminThemeStore() : useThemeStore()
const scenes = { neon, bento, terminal }
function greeting(hour) {
  if (hour < 5 || hour >= 18) return '晚上好'
  if (hour < 11) return '早上好'
  return hour < 14 ? '中午好' : '下午好'
}
</script>
<style scoped>
.welcome-maple { width:clamp(48px,9cqi,106px); pointer-events:none }
.city-banner:has(.welcome-maple) { grid-template-columns:auto minmax(0,1fr); gap:2.4%; }
.city-banner {
  position:relative; isolation:isolate; display:grid; align-items:center; box-sizing:border-box;
  overflow:hidden; min-height:clamp(176px,14vw,226px); border-radius:var(--panel-radius);
  background:var(--sky); border:1px solid var(--panel-edge); box-shadow:var(--panel-shadow);
  grid-column:1/-1; padding:24px 3.8%; container-type:inline-size;
}
.city-scene,.city-scene img,.city-scene::after {
  position:absolute; inset:0; width:100%; height:100%; pointer-events:none;
}
.city-scene { z-index:-1; overflow:hidden }
.city-scene::after {
  content:""; background:linear-gradient(90deg,var(--sky),color-mix(in srgb,var(--sky) 84%,transparent) 25%,transparent 60%);
}
.city-scene img { left:auto; width:75%; object-fit:cover; object-position:50% 73%; mask-image:linear-gradient(90deg,transparent,black 40%) }
.city-scene.terminal img { transform:scaleX(-1); mask-image:linear-gradient(-90deg,transparent,black 40%) }
.city-banner h2 {
  display:flex; align-items:center; font-size:clamp(24px,3cqi,36px); line-height:1.4;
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
  .city-scene img { width:100%; object-position:50% 68% }
  .city-scene::after { background:linear-gradient(90deg,var(--sky),color-mix(in srgb,var(--sky) 90%,transparent) 41%,transparent 77%) }
  .city-banner h2 { font-size:clamp(17px,5cqi,26px); max-width:90% }
  .city-banner :deep(.home-calendar-lunar) { display:none }
  .city-banner :deep(.home-calendar *),.city-banner :deep(.home-weather-description),.city-identity { font-size:12px }
  .city-banner :deep(.home-weather-reading) { gap:6px }
  .city-banner :deep(.home-weather-temperature) { font-size:16px }
}
</style>
