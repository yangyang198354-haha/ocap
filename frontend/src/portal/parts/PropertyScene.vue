<template>
  <div class="property-scene" :class="{ parking, 'cover-only': !$slots.default }">
    <img class="property-background" :src="covers[`../../../../miniprogram/static/me/${theme.current}.jpg`]" alt="" />
    <template v-if="$slots.default">
      <PersonalIcon :name="parking ? 'parking' : icon" />
      <div class="property-copy"><slot /></div>
    </template>
  </div>
</template>

<script setup>
import { useThemeStore } from '@/theme/store'
import PersonalIcon from './PersonalIcon.vue'

defineProps({ parking: Boolean, icon: { type:String, default:'home' } })
const theme = useThemeStore()
const covers = import.meta.glob('../../../../miniprogram/static/me/*.jpg', { eager: true, import: 'default' })
</script>
