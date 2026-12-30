<template>
  <Units v-if="wide" :section="section" />
  <MobileUnits v-else :section="section" />
</template>
<script setup>
import { useIsWide } from '@/layout/useBreakpoint'
import Units from './Units.vue'
import MobileUnits from './units/MobileUnits.vue'

defineProps({ section: String })
const wide = useIsWide()
</script>
