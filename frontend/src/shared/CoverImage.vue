<template>
  <div class="cover-image">
    <img :src="src" :alt="alt" :loading="loading" :class="{ 'has-crop': validCrop }" :style="imageStyle" />
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { isValidCrop } from './coverCrop'

const props = defineProps({ src: String, alt: { type: String, default: '' }, crop: Object, loading: String })
const validCrop = computed(() => isValidCrop(props.crop))
const imageStyle = computed(() => {
  if (!validCrop.value) return undefined
  const { x, y, width, height } = props.crop
  return { width: `${100 / width}%`, height: `${100 / height}%`, left: `${-100 * x / width}%`, top: `${-100 * y / height}%` }
})
</script>

<style scoped>
.cover-image { position: relative; overflow: hidden; aspect-ratio: 2.35 / 1; }
.cover-image img { display: block; width: 100%; height: 100%; object-fit: cover; }
.cover-image img.has-crop { position: absolute; max-width: none; object-fit: fill; }
</style>
