<template>
  <section class="city-banner" :class="{ 'phone-welcome': !!$slots.avatar }" aria-label="欢迎">
    <div class="city-scene" :class="theme.current" aria-hidden="true">
      <img class="landscape" :src="scenes[theme.current]" alt="" decoding="async" />
    </div>
    <CyberMaple v-if="!admin" class="welcome-maple" :theme="theme.current" />
    <HomeWeather v-slot="{ hour }" :calendar-only="admin">
      <slot name="avatar" />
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
.city-banner.phone-welcome { display:block; min-height:135px; padding:12px 14px }
.phone-welcome .welcome-maple {
  position:absolute; left:77%; top:48%; width:32%; max-width:128px; transform:translate(-50%,-50%);
}
.phone-welcome .maple-terminal { top:50%; width:29%; max-width:116px }
@container (max-width:315px) {
  .phone-welcome .welcome-maple { left:85%; width:25% }
}
.phone-welcome :deep(.home-weather-capsule) {
  position:relative; display:grid; grid-template-columns:36px minmax(0,1fr); align-items:center; column-gap:8px;
}
.phone-welcome h2,.phone-welcome .hero-sk-title {
  grid-area:1/2; margin:0; max-width:calc(68% - 14px); font-size:18px; min-width:0;
}
.phone-welcome :deep(.home-calendar) { grid-area:2/2; color:var(--muted) }
.phone-welcome :deep(.home-calendar-main) { gap:5px }
@container (max-width:285px) {
  .phone-welcome :deep(.home-calendar-main) { gap:3px }
  .phone-welcome :deep(.home-calendar-main .ui-icon) { width:14px; height:14px }
}
.phone-welcome :deep(.home-calendar *) { font-size:12px }
.phone-welcome :deep(.home-calendar-lunar),.phone-welcome :deep(.home-weather-location) { display:none }
.phone-welcome :deep(.home-weather-summary) { grid-area:3/1/4/-1; justify-self:start; margin:6px 0; font-size:13px }
.phone-welcome :deep(.home-weather-temperature) { color:var(--accent); font-size:14px }
.phone-welcome .city-identity {
  grid-area:4/1/5/-1; justify-self:start; gap:6px; margin:0; padding:3px 8px; border-radius:14px;
  background:var(--tint); color:var(--accent); font-size:12px;
}
.phone-welcome :deep(.invite-trigger) { padding:0 2px }
.phone-welcome :deep(.home-weather-panel) { position:relative; margin-top:4px; font-size:11px }
.phone-welcome .city-scene img { width:100%; object-position:center; mask-image:none }
.phone-welcome .city-scene.terminal img { object-fit:fill }
.phone-welcome .neon::after { background:linear-gradient(90deg,#100f2c,#100f2ce6 41%,transparent 77%),radial-gradient(ellipse at 93% 20%,#c865f830,transparent 48%) }
.phone-welcome .bento::after { background:linear-gradient(90deg,#f4f6ff,#f4f6ffe6 41%,transparent 77%),radial-gradient(ellipse at 87% 14%,#fff8,transparent 50%) }
.phone-welcome .terminal::after { background:repeating-linear-gradient(#cdff9c0a 0 1px,transparent 1px 4px),linear-gradient(90deg,#090f0c,#090f0ce6 41%,transparent 77%),radial-gradient(circle at 75% 50%,#95b85952,transparent 36%) }
</style>
