<template>
  <div :class="{ 'maple-terminal': theme === 'terminal' }" aria-hidden="true">
    <div class="maple-blade">
      <img class="maple-image" :src="leaves[theme]" alt="" />
      <i v-for="branch in branches" :key="branch" class="maple-pulse" :class="'vein-' + branch" />
    </div>
  </div>
</template>
<script setup>
defineProps({ theme: { type: String, required: true } })
import bentoLeaf from '../../../miniprogram/static/login/bento-maple.png'
import neonLeaf from '../../../miniprogram/static/login/neon-maple.png'
import terminalLeaf from '../../../miniprogram/static/login/terminal-maple.png'

const leaves = { bento: bentoLeaf, neon: neonLeaf, terminal: terminalLeaf }
const branches = ['stem', 'center', 'east', 'west', 'fork', 'tip', 'lower-east', 'lower-west']
</script>
<style scoped src="../../../miniprogram/theme/welcome-maple.css"></style>
<style scoped>
:global(html.reduce-portal-motion .maple-blade), :global(html.reduce-portal-motion .maple-pulse),
:global(html[data-perf=low] .maple-blade), :global(html[data-perf=low] .maple-pulse) { animation:none }
</style>
