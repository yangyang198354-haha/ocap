<template>
  <router-link :to="admin ? '/admin/cyber/knowledge' : '/cyber'" class="cyber-link">
    <template v-if="admin">
      <CyberCore />
      <strong>赛博管理 ↗</strong>
      <span>管理小区知识库</span>
    </template>
    <template v-else>
      <CyberOrb sidebar class="portal-orb" />
      <strong class="portal-caption">在赛博宇宙冥想<span aria-hidden="true">↗</span></strong>
    </template>
  </router-link>
</template>
<script setup>
import CyberCore from './CyberCore.vue'
import CyberOrb from '@/portal/CyberOrb.vue'
defineProps({ admin: Boolean })
</script>
<style scoped>
.cyber-link{--ac:var(--accent);--alt:var(--accent-2);--edge:var(--line);--r:var(--radius-lg);--light:color-mix(in srgb,var(--accent) 10%,transparent);display:flex;align-items:center;justify-content:center;isolation:isolate;color:var(--text);margin-inline:14px;margin-bottom:16px;box-sizing:border-box}
.cyber-link{margin-top:auto;flex-direction:column;padding:0 8px 17px;position:relative;min-height:173px}
.cyber-link:before{content:"";position:absolute;inset:46px 2px 0;border:1px solid var(--edge);background:radial-gradient(ellipse at top,var(--light),transparent),linear-gradient(145deg,color-mix(in srgb,var(--alt) 16%,transparent),var(--light));border-radius:var(--r);z-index:-1}
.singularity,.cyber-link .portal-orb{width:100%;height:100px;flex:none;transition:transform .5s}
.cyber-link .portal-orb{height:120px;max-width:230px}
@media(prefers-reduced-motion:no-preference){
 .cyber-link:is(:hover,:focus-visible) :is(.singularity,.portal-orb){transform:scale(1.07)}
}
.cyber-link strong{display:flex;align-items:center;gap:5px;margin:7px 0 4px}
.cyber-link span{font-size:12px;color:var(--muted)}
.cyber-link .portal-caption{font-size:14px;letter-spacing:.04em;margin-top:0}
.portal-caption span{color:var(--accent-text);font-size:15px}
</style>
