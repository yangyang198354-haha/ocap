<template>
  <router-link :to="admin ? '/admin/cyber/knowledge' : '/cyber'" class="cyber-link">
    <CyberCore />
    <strong>{{ admin ? '赛博管理' : '问问赛博' }} ↗</strong>
    <span>{{ admin ? '管理小区知识库' : '你的小区知识助手' }}</span>
  </router-link>
</template>
<script setup>
import CyberCore from './CyberCore.vue'
defineProps({ admin: Boolean })
</script>
<style scoped>
.cyber-link{--ac:var(--accent);--alt:var(--accent-2);--edge:var(--line);--r:var(--radius-lg);--light:color-mix(in srgb,var(--accent) 10%,transparent);display:flex;align-items:center;justify-content:center;isolation:isolate;color:var(--text);margin-inline:14px;margin-bottom:16px;box-sizing:border-box}
.cyber-link{margin-top:auto;flex-direction:column;padding:0 8px 17px;position:relative;min-height:173px}
.cyber-link:before{content:"";position:absolute;inset:46px 2px 0;border:1px solid var(--edge);background:radial-gradient(ellipse at top,var(--light),transparent),linear-gradient(145deg,color-mix(in srgb,var(--alt) 16%,transparent),var(--light));border-radius:var(--r);z-index:-1}
.singularity{width:100%;height:100px;flex:none;transition:transform .5s}
@media(prefers-reduced-motion:no-preference){
 .cyber-link:is(:hover,:focus-visible) .singularity{transform:scale(1.07)}
}
.cyber-link strong{display:flex;align-items:center;gap:5px;margin:7px 0 4px}
.cyber-link span{font-size:12px;color:var(--muted)}
</style>
