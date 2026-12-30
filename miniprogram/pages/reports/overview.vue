<template>
  <ThemeRoot :motion="motion">
    <ReportBrowser ref="browser" />
  </ThemeRoot>
</template>
<script setup>
import { onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { usePortalMotion } from '@/utils/portalMotion'
import ReportBrowser from './ReportBrowser.vue'
import { useReportBrowser } from './useReportBrowser'

const motion = usePortalMotion('/pages/reports/overview')
const browser = useReportBrowser()
// 首次挂载由组件加载，切回常驻标签时更新余额及报表。
let shown = false
onShow(() => {
  if (shown) return browser.value?.refresh()
  shown = true
})
</script>
