<template>
  <Reports v-if="desktop" />
  <MobileReports v-else />
</template>

<script setup>
import { defineAsyncComponent } from 'vue'
import { useIsWide } from '@/layout/useBreakpoint'
import MobileReports from './MobileReports.vue'
const desktop = useIsWide()
const Reports = defineAsyncComponent(() => import('./Reports.vue'))
</script>
