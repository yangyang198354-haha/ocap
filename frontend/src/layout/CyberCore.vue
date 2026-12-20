<template>
    <svg :class="['singularity',state,{small}]" viewBox="-90 -52 180 104" aria-hidden="true">
      <defs>
        <linearGradient :id="`${uid}-spectrum`" x1="0" y1=".75" x2="1" y2=".25">
          <stop stop-color="var(--alt)"/><stop offset=".38" stop-color="var(--ac)"/>
          <stop offset=".58" stop-color="white"/><stop offset="1" stop-color="var(--alt)"/>
        </linearGradient>
        <radialGradient :id="`${uid}-void`" fx=".42" fy=".56">
          <stop stop-color="white"/><stop offset=".22" stop-color="var(--spark)"/><stop offset=".56" stop-color="var(--ac)"/><stop offset=".85" stop-color="var(--abyss)"/>
          <stop offset="1" stop-color="var(--alt)"/>
        </radialGradient>
        <radialGradient :id="`${uid}-corona`">
          <stop offset=".28" stop-color="var(--ac)"/><stop offset=".51" stop-color="var(--alt)" stop-opacity=".42"/>
          <stop offset="1" stop-color="var(--alt)" stop-opacity="0"/>
        </radialGradient>
        <filter :id="`${uid}-diffusion`" x="-60%" y="-80%" width="220%" height="260%">
          <feGaussianBlur stdDeviation="3"/>
        </filter>
        <path :id="`${uid}-horizon`" d="M-72 0Q-34 2-23-11C-12-29 12-29 23-11Q34 2 72 0Q35 1 24-7C9-23-9-23-24-7Q-35 1-72 0"/>
        <path :id="`${uid}-stream`" d="M-78 0Q-44 1-21 7Q0 12 21 7Q44 1 78 0Q43 4 22 10Q0 16-22 10Q-43 4-78 0"/>
      </defs>
      <circle v-if="state === 'speaking'" class="wave" r="26" fill="none" stroke="var(--ac)"/>
      <ellipse class="aura" rx="67" ry="51" :fill="`url(#${uid}-corona)`"/>
      <g v-if="!small || state === 'thinking'" class="dust" fill="var(--ac)">
        <circle v-for="(star,i) in stars" :key="i" :style="{ animationDelay: -i*.37+'s' }" v-bind="star" />
      </g>
      <g v-if="!small" fill="none" stroke="var(--ac)" class="dial">
        <circle r="41" stroke-dasharray=".8 4.1" stroke-width="2.6" opacity=".58"/>
        <circle r="37" stroke-dasharray="27 9 2 30 55 18 2 15 40 34" stroke-width=".7" opacity=".7"/>
        <circle r="46" stroke-dasharray="1 56.8" stroke-width="5"/>
      </g>
      <g transform="rotate(-20)" :fill="`url(#${uid}-spectrum)`">
        <g fill="none" :stroke="`url(#${uid}-spectrum)`">
          <ellipse rx="78" ry="12" opacity=".42" stroke-width=".7"/>
          <ellipse rx="65" ry="9" stroke-width=".8" stroke-dasharray="80 8 64 12 28 12"/>
          <ellipse rx="54" ry="5" stroke-width="1.5"/>
          <path d="M-82 0H82" stroke-width=".6"/>
        </g>
        <circle r="24" :fill="`url(#${uid}-void)`" :stroke="`url(#${uid}-spectrum)`" stroke-width="1.6"/>
        <circle r="18" fill="none" :stroke="`url(#${uid}-spectrum)`" stroke-width=".55"/>
        <g :filter="`url(#${uid}-diffusion)`">
          <use :href="`#${uid}-horizon`"/><use :href="`#${uid}-stream`"/>
          <ellipse rx="62" ry="3" opacity=".38"/>
        </g>
        <use :href="`#${uid}-horizon`"/><use :href="`#${uid}-stream`"/>
        <path d="M-60 2Q-22 8 0 8T60 2M-65 6Q-34 12-18 17T18 17T65 6" fill="none" :stroke="`url(#${uid}-spectrum)`" stroke-width=".8"/>
        <path d="M-57 2Q-9 13 12 9Q-14 16-57 2M-23-10Q-13-27 4-23Q-12-23-23-10" fill="white"/>
        <circle cx="-57" cy="8" r="1.7"/><circle cx="67" cy="-6" r="1.25"/>
      </g>
      <path class="scan" stroke="var(--ac)" stroke-width=".6" d="M-17 0H17 M-16 3H16 M-16 -3H16"/>
    </svg>
</template>
<script setup>
import { useId } from 'vue'
defineProps({ small: Boolean, state: String })
const uid = useId()
const stars = Array.from({ length: 80 }, (_, i) => {
  const angle = i * 2.39996
  const radius = 25 + i * 17 % 22
  return { cx: radius * Math.cos(angle), cy: radius * Math.sin(angle), r: i % 11 ? .55 : 1.15, opacity: .36 + i % 6 / 9 }
})
</script>
<style scoped>
.singularity{display:block;--cycle:5s;overflow:visible}
.aura{animation:breathe 4s ease-in-out infinite;transition:filter .35s}
.dust{animation:spin 30s linear infinite}.dial{animation:spin 42s linear infinite}
.dust circle{animation:gather var(--cycle) ease-in infinite}
.scan,.wave{display:none}
html[data-theme="terminal"] .singularity .scan{display:block;animation:sweep 3s ease-in-out infinite}
.singularity.thinking{--cycle:.68s}
.speaking .wave{display:block;animation:ripple .8s ease-out infinite}
.speaking .aura{animation-duration:.8s}
@keyframes ripple{from{transform:scale(.9);opacity:1}to{transform:scale(1.92);opacity:0}}
@keyframes gather{0%{opacity:0;transform:scale(1.12)}40%{opacity:1}100%{opacity:0;transform:scale(.55)}}

@keyframes breathe{50%{transform:scale(.89);opacity:.62}}
@keyframes sweep{0%,100%{transform:translateY(-13px);opacity:.1}50%{transform:translateY(13px);opacity:.9}}

@keyframes spin{to{transform:rotate(360deg)}}
.thinking .dust{animation-duration:1.6s}
.singularity.small{width:50px;flex:none}
.singularity.small:not(.thinking,.speaking) *{animation:none}
@media(prefers-reduced-motion:reduce){.singularity *{animation:none!important}}
</style>
