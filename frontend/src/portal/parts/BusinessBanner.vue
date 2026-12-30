<template>
  <section class="business-banner" :class="{ activity }">
    <img class="scene" :src="scenes[`../../../../miniprogram/static/${activity ? 'profile' : 'me'}/${theme.current}.jpg`]" alt="" />
    <BusinessArt :name="name" />
    <div class="copy">
      <span class="eyebrow">{{ label }}</span>
      <component :is="activity ? 'h1' : 'h2'"><slot /></component>
      <span>{{ description }}</span>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import { useThemeStore } from '@/theme/store'
import BusinessArt from './BusinessArt.vue'

const props = defineProps({
  name: { type: String, required: true },
  label: { type: String, required: true },
  description: { type: String, required: true }
})
const theme = useThemeStore()
const activity = computed(() => ['survey', 'vote'].includes(props.name))
const scenes = import.meta.glob('../../../../miniprogram/static/{me,profile}/*.jpg', {
  eager: true, import: 'default'
})
</script>

<style scoped>
.business-banner {
  box-sizing:border-box; min-width:0; position:relative; isolation:isolate; overflow:hidden; display:grid; align-items:center;
  grid-template-columns:clamp(86px,9vw,130px) minmax(0,1fr) 36%; column-gap:clamp(16px,1.8vw,26px);
  min-height:158px; padding:20px 3%; background:var(--sky); color:var(--text);
  border:1px solid var(--panel-edge); border-radius:var(--panel-radius);
}
.scene {
  position:absolute; z-index:-1; right:0; top:0; height:100%; width:54%;
  object-fit:cover; object-position:right center; mask-image:linear-gradient(90deg,transparent,black 58%);
}
.activity .scene { object-position:right 28% }
.business-art { width:100%; height:114px }
.copy { overflow-wrap:anywhere; font-size:14px; text-align:left }
.eyebrow { color:var(--accent-text); font-weight:650 }
.copy :is(h1,h2) { margin:6px 0 8px; font-size:clamp(20px,2.1vw,29px); line-height:1.25; color:inherit }
@media(max-width:760px) {
  .business-banner { min-height:129px; padding:14px; grid-template-columns:21% minmax(0,1fr) 18%; column-gap:2% }
  .business-art { height:84px; max-width:108px }
  .copy { font-size:12px }
  .scene { width:51% }
  .activity { grid-template-columns:21% minmax(0,1fr); column-gap:3% }
  .activity .scene { width:100%; mask-image:linear-gradient(90deg,transparent 40%,color-mix(in srgb, black 28%, transparent)) }
}
</style>
