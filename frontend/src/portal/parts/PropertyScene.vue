<template>
  <div class="property-scene" :class="{ parking }">
    <svg v-if="parking" viewBox="0 0 360 144" aria-hidden="true">
      <circle cx="230" cy="60" r="42" fill="var(--sky-sun)" opacity=".24" />
      <circle cx="230" cy="60" r="31" fill="var(--sky-sun)" />
      <path d="M120 55h80m-40-17h70m65 12h58" stroke="var(--surface)" stroke-width="3" opacity=".65"/>
      <ellipse cx="256" cy="130" rx="99" ry="6" fill="var(--text)" opacity=".16"/>
      <path fill="var(--accent)" stroke="var(--surface)" d="M160 105Q160 89 200 83L234 53H296L336 86L350 92V117H161Z"/>
      <path fill="var(--surface)" d="M214 82L238 58H260V82ZM267 58H295L322 82H267Z"/>
      <path d="M165 99h19m147-6h15" stroke="var(--sky-sun)" stroke-width="6"/>
      <g v-for="x in [202,310]" :key="x"><circle :cx="x" cy="113" r="17" fill="var(--text)"/><circle :cx="x" cy="113" r="8" fill="var(--surface)"/></g>
    </svg>
    <slot />
  </div>
</template>
<script setup>
defineProps({ parking: Boolean })
</script>
