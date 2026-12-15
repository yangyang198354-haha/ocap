<template>
  <router-link :to="admin ? '/admin/cyber/knowledge' : '/cyber'" class="cyber-link">
    <svg class="singularity" viewBox="-90 -52 180 104" aria-hidden="true">
      <defs>
        <linearGradient id="spectrum" x1="0" y1=".75" x2="1" y2=".25">
          <stop stop-color="var(--alt)"/><stop offset=".38" stop-color="var(--ac)"/>
          <stop offset=".58" stop-color="white"/><stop offset="1" stop-color="var(--alt)"/>
        </linearGradient>
        <radialGradient id="void" fx=".42" fy=".56">
          <stop offset=".55" stop-color="var(--void-core)"/><stop offset=".85" stop-color="var(--abyss)"/>
          <stop offset="1" stop-color="var(--alt)"/>
        </radialGradient>
        <radialGradient id="corona">
          <stop offset=".28" stop-color="var(--ac)"/><stop offset=".51" stop-color="var(--alt)" stop-opacity=".42"/>
          <stop offset="1" stop-color="var(--alt)" stop-opacity="0"/>
        </radialGradient>
        <filter id="diffusion" x="-60%" y="-80%" width="220%" height="260%">
          <feGaussianBlur stdDeviation="3"/>
        </filter>
        <path id="horizon" d="M-72 0Q-34 2-23-11C-12-29 12-29 23-11Q34 2 72 0Q35 1 24-7C9-23-9-23-24-7Q-35 1-72 0"/>
        <path id="stream" d="M-78 0Q-44 1-21 7Q0 12 21 7Q44 1 78 0Q43 4 22 10Q0 16-22 10Q-43 4-78 0"/>
      </defs>
      <ellipse rx="67" ry="51" fill="url(#corona)"/>
      <g class="dust" fill="var(--ac)">
        <circle v-for="(star,i) in stars" :key="i" v-bind="star" />
      </g>
      <g fill="none" stroke="var(--ac)" class="dial">
        <circle r="41" stroke-dasharray=".8 4.1" stroke-width="2.6" opacity=".58"/>
        <circle r="37" stroke-dasharray="27 9 2 30 55 18 2 15 40 34" stroke-width=".7" opacity=".7"/>
        <circle r="46" stroke-dasharray="1 56.8" stroke-width="5"/>
      </g>
      <g transform="rotate(-20)" fill="url(#spectrum)">
        <g fill="none" stroke="url(#spectrum)">
          <ellipse rx="78" ry="12" opacity=".42" stroke-width=".7"/>
          <ellipse rx="65" ry="9" stroke-width=".8" stroke-dasharray="80 8 64 12 28 12"/>
          <ellipse rx="54" ry="5" stroke-width="1.5"/>
          <path d="M-82 0H82" stroke-width=".6"/>
        </g>
        <circle r="24" fill="url(#void)" stroke="url(#spectrum)" stroke-width="1.6"/>
        <circle r="18" fill="var(--void-core)" stroke="url(#spectrum)" stroke-width=".55"/>
        <g filter="url(#diffusion)">
          <use href="#horizon"/><use href="#stream"/>
          <ellipse rx="62" ry="3" opacity=".38"/>
        </g>
        <use href="#horizon"/><use href="#stream"/>
        <path d="M-60 2Q-22 8 0 8T60 2M-65 6Q-34 12-18 17T18 17T65 6" fill="none" stroke="url(#spectrum)" stroke-width=".8"/>
        <path d="M-57 2Q-9 13 12 9Q-14 16-57 2M-23-10Q-13-27 4-23Q-12-23-23-10" fill="white"/>
        <circle cx="-57" cy="8" r="1.7"/><circle cx="67" cy="-6" r="1.25"/>
      </g>
    </svg>
    <strong>{{ admin ? '赛博管理' : '问问赛博' }} ↗</strong>
    <span>{{ admin ? '管理小区知识库' : '你的小区知识助手' }}</span>
  </router-link>
</template>
<script setup>
defineProps({ admin: Boolean })
const stars = Array.from({ length: 80 }, (_, i) => {
  const angle = i * 2.39996
  const radius = 25 + i * 17 % 22
  return { cx: radius * Math.cos(angle), cy: radius * Math.sin(angle), r: i % 11 ? .55 : 1.15, opacity: .36 + i % 6 / 9 }
})
</script>
<style scoped>
.cyber-link{--ac:var(--accent);--alt:var(--accent-2);--edge:var(--line);--r:var(--radius-lg);--light:color-mix(in srgb,var(--accent) 10%,transparent);display:flex;align-items:center;justify-content:center;isolation:isolate;color:var(--text);margin-inline:14px;margin-bottom:16px;box-sizing:border-box}
.cyber-link{margin-top:auto;flex-direction:column;padding:0 8px 17px;position:relative;min-height:173px}
.cyber-link:before{content:"";position:absolute;inset:46px 2px 0;border:1px solid var(--edge);background:radial-gradient(ellipse at top,var(--light),transparent),linear-gradient(145deg,color-mix(in srgb,var(--alt) 16%,transparent),var(--light));border-radius:var(--r);z-index:-1}
.singularity{width:100%;height:100px;flex:none;transition:transform .5s}
.singularity{--alt:var(--portal-glow,var(--accent-2));--ac:var(--portal-light,var(--accent))}
@keyframes orbit{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:no-preference){
 .singularity .dial{animation:orbit 62s linear infinite}
 .singularity .dust{animation:orbit 97s linear infinite reverse}
 .cyber-link:is(:hover,:focus-visible) .singularity{transform:scale(1.07)}
}
.cyber-link strong{display:flex;align-items:center;gap:5px;margin:7px 0 4px}
.cyber-link span{font-size:12px;color:var(--muted)}
</style>
