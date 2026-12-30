<template>
  <ThemeRoot>
    <ReportBrowser v-if="query" ref="browser" :query="query" />
  </ThemeRoot>
</template>
<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ReportBrowser from './ReportBrowser.vue'
import { useReportBrowser } from './useReportBrowser'

const browser = useReportBrowser()
const query = ref(null)
onLoad(options => { query.value = options || {} })
</script>
